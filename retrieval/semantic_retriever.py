
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
from neo4j import Driver

logger = logging.getLogger(__name__)


class SemanticRetriever:
    """
    Retrieves semantically similar biomedical entities using
    precomputed entity embeddings and cosine similarity.

    The retrieved entity names are checked against Neo4j before
    they are returned.
    """

    def __init__(
        self,
        driver: Driver,
        embedding_file: str | Path = (
            "data/mkg_gc_original/embedding_vectors.npz"
        ),
    ) -> None:

        self.driver = driver
        self.embedding_file = Path(embedding_file)

        if not self.embedding_file.exists():
            raise FileNotFoundError(
                f"Embedding file not found: {self.embedding_file}"
            )

        self._load_embeddings()

    def _load_embeddings(self) -> None:
        """Load and normalize the saved embedding vectors."""

        data = np.load(self.embedding_file, allow_pickle=False)

        required = {"entity_ids", "entity_names", "vectors"}

        if not required.issubset(set(data.files)):
            raise ValueError(
                f"Embedding file must contain: {required}"
            )

        self.entity_ids = data["entity_ids"].astype(str)
        self.entity_names = data["entity_names"].astype(str)
        vectors = data["vectors"].astype(np.float32)

        if vectors.ndim != 2:
            raise ValueError("Embedding vectors must be a 2D matrix.")

        if len(self.entity_names) != len(vectors):
            raise ValueError("Entity names and vectors do not match.")

        if len(self.entity_ids) != len(vectors):
            raise ValueError("Entity IDs and vectors do not match.")

        if not np.isfinite(vectors).all():
            raise ValueError("Embedding vectors contain invalid values.")

        norms = np.linalg.norm(vectors, axis=1, keepdims=True)

        if np.any(norms == 0):
            raise ValueError("Zero-length embedding vector detected.")

        self.vectors = vectors / norms

        self.name_to_index = {
            name.casefold().strip(): index
            for index, name in enumerate(self.entity_names)
        }

        logger.info(
            "Loaded %d entity embeddings with dimension %d",
            len(self.entity_names),
            self.vectors.shape[1],
        )

    def _find_graph_entities(
        self,
        names: list[str],
        target_entity_types: list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Verify semantic candidates against the Neo4j graph."""

        if not names:
            return {}

        query = """
        MATCH (n:Entity)
        WHERE toLower(trim(n.name)) IN $names
        RETURN
            elementId(n) AS element_id,
            n.name AS name,
            labels(n) AS labels
        """

        graph_entities: dict[str, dict[str, Any]] = {}

        with self.driver.session() as session:
            records = session.run(query, names=names)

            for record in records:
                labels = list(record["labels"])

                if target_entity_types:
                    if not any(
                        label in labels
                        for label in target_entity_types
                    ):
                        continue

                key = str(record["name"]).casefold().strip()

                graph_entities[key] = {
                    "element_id": record["element_id"],
                    "name": record["name"],
                    "labels": labels,
                }

        return graph_entities

    def retrieve(
        self,
        source_entities: list[str],
        top_k: int = 20,
        min_similarity: float = 0.0,
        target_entity_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Find semantically similar entities for each source entity.

        Args:
            source_entities: Canonical names from query processing.
            top_k: Maximum candidates per source entity.
            min_similarity: Minimum cosine similarity threshold.
            target_entity_types: Optional Neo4j labels to retain.

        Returns:
            Semantic candidate records verified against Neo4j.
        """

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        if not -1.0 <= min_similarity <= 1.0:
            raise ValueError(
                "min_similarity must be between -1 and 1."
            )

        if not source_entities:
            return []

        semantic_candidates: list[dict[str, Any]] = []

        for source_name in source_entities:

            source_key = str(source_name).casefold().strip()
            source_index = self.name_to_index.get(source_key)

            if source_index is None:
                logger.warning(
                    "No embedding found for source entity: %s",
                    source_name,
                )
                continue

            source_vector = self.vectors[source_index]

            similarities = self.vectors @ source_vector

            # Exclude the source entity itself.
            similarities[source_index] = -np.inf

            candidate_count = min(top_k, len(similarities) - 1)

            candidate_indices = np.argpartition(
                similarities,
                -candidate_count,
            )[-candidate_count:]

            candidate_indices = candidate_indices[
                np.argsort(similarities[candidate_indices])[::-1]
            ]

            for index in candidate_indices:

                similarity = float(similarities[index])

                if similarity < min_similarity:
                    continue

                semantic_candidates.append({
                    "source_name": str(
                        self.entity_names[source_index]
                    ),
                    "target_name": str(self.entity_names[index]),
                    "target_embedding_id": str(self.entity_ids[index]),
                    "semantic_similarity": similarity,
                    "retrieval_method": "semantic",
                })

        if not semantic_candidates:
            return []

        candidate_names = list({
            item["target_name"].casefold().strip()
            for item in semantic_candidates
        })

        graph_entities = self._find_graph_entities(
            candidate_names,
            target_entity_types,
        )

        verified_results = []

        for candidate in semantic_candidates:

            key = candidate["target_name"].casefold().strip()
            graph_entity = graph_entities.get(key)

            if graph_entity is None:
                continue

            result = dict(candidate)

            result.update({
                "target_name": graph_entity["name"],
                "target_element_id": graph_entity["element_id"],
                "target_labels": graph_entity["labels"],
                "graph_verified": True,
            })

            verified_results.append(result)

        verified_results.sort(
            key=lambda item: item["semantic_similarity"],
            reverse=True,
        )

        return verified_results
