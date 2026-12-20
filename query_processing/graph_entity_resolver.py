
from __future__ import annotations

import csv
import logging
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase

logger = logging.getLogger(__name__)


DEFAULT_ENTITY_TYPE_MAPPING = {
    "GENE": "Gene",
    "GENE_OR_GENE_PRODUCT": "Gene",
    "DISEASE": "Disease",
    "CHEMICAL": "Drug",
    "DRUG": "Drug",
    "TARGET": "Target",
}


def normalize_entity_name(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = value.casefold().strip()
    value = re.sub(r"\s*(['\u2019])\s*", "'", value)
    value = re.sub(r"\s+", " ", value)
    return value


class GraphEntityResolver:

    def __init__(
        self,
        config: dict[str, Any],
        driver: Any | None = None,
    ) -> None:

        self.config = config
        self.database = config.get("database", "neo4j")
        self.max_candidates = int(config.get("max_candidates", 5))

        if self.max_candidates < 1:
            raise ValueError("max_candidates must be at least 1")

        self.entity_type_mapping = {
            **DEFAULT_ENTITY_TYPE_MAPPING,
            **config.get("entity_type_mapping", {}),
        }

        node_config = config.get("node", {})

        self.common_label = node_config.get("common_label", "Entity")
        self.name_property = node_config.get("name_property", "name")

        for identifier in (self.common_label, self.name_property):
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
                raise ValueError(f"Invalid Neo4j identifier: {identifier}")

        mapping_path = Path(
            config.get(
                "mapping_path",
                "data/final_entity_mapping.csv",
            )
        )

        if not mapping_path.is_absolute():
            mapping_path = Path.cwd() / mapping_path

        if not mapping_path.exists():
            raise FileNotFoundError(
                f"Entity mapping file not found: {mapping_path}"
            )

        self.entity_mapping = {}

        with mapping_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as handle:

            reader = csv.DictReader(handle)

            required_columns = {
                "neo4j_name",
                "catalogue_id",
            }

            if not required_columns.issubset(reader.fieldnames or []):
                raise ValueError(
                    "Entity mapping CSV has missing required columns."
                )

            for row in reader:
                name = normalize_entity_name(row["neo4j_name"])
                catalogue_id = row["catalogue_id"].strip()

                if name and catalogue_id:
                    self.entity_mapping[name] = catalogue_id

        logger.info(
            "Loaded %d verified graph entity mappings.",
            len(self.entity_mapping),
        )

        self.driver = driver

        if self.driver is None:
            uri = config.get("uri")
            username = config.get("username", "neo4j")
            password = os.getenv("NEO4J_PASSWORD")

            if not uri or not password:
                raise ValueError(
                    "Configure Neo4j URI and set the NEO4J_PASSWORD "
                    "environment variable."
                )

            self.driver = GraphDatabase.driver(
                uri,
                auth=(username, password),
            )

        self.query = f"""
        MATCH (n:{self.common_label})
        WHERE toLower(n.{self.name_property}) = $normalized_name
          AND (
              $expected_type IS NULL
              OR $expected_type IN labels(n)
          )
        RETURN
            n.{self.name_property} AS name,
            labels(n) AS labels
        LIMIT $candidate_limit
        """

    def verify_connection(self) -> bool:
        try:
            self.driver.verify_connectivity()
            logger.info("Neo4j connection verified.")
            return True
        except Exception:
            logger.exception("Neo4j connection failed.")
            return False

    def resolve(self, mention: Any) -> dict[str, Any]:

        original_name = getattr(mention, "text", "") or ""

        # IMPORTANT:
        # Use the canonical name produced by EntityNormalizer.
        # Fall back to the original NER mention if unavailable.
        lookup_name = (
            getattr(mention, "canonical_name", None)
            or original_name
        )

        normalized_name = normalize_entity_name(lookup_name)

        raw_label = str(getattr(mention, "label", "")).upper()
        expected_type = self.entity_type_mapping.get(raw_label)

        if not normalized_name:
            return self._unresolved(
                mention, "empty_entity_name"
            )

        logger.info(
            "Resolving '%s' using graph lookup name '%s'.",
            original_name,
            lookup_name,
        )

        try:
            with self.driver.session(database=self.database) as session:
                records = session.run(
                    self.query,
                    normalized_name=normalized_name,
                    expected_type=expected_type,
                    candidate_limit=self.max_candidates,
                )
                candidates = [record.data() for record in records]

        except Exception:
            logger.exception(
                "Neo4j resolution failed for %s", original_name
            )
            raise

        if not candidates:
            return self._unresolved(
                mention, "no_matching_graph_node"
            )

        if len(candidates) > 1:
            mention.canonical_name = None
            mention.canonical_id = None
            mention.linking_status = "ambiguous"
            mention.candidates = candidates

            return {
                "status": "ambiguous",
                "mention": original_name,
                "candidates": candidates,
            }

        candidate = candidates[0]

        catalogue_id = self.entity_mapping.get(
            normalize_entity_name(candidate["name"])
        )

        if catalogue_id is None:
            return self._unresolved(
                mention, "catalogue_mapping_not_found"
            )

        mention.canonical_name = candidate["name"]
        mention.canonical_id = catalogue_id
        mention.linking_status = "linked"
        mention.candidates = candidates

        return {
            "status": "linked",
            "mention": original_name,
            "candidate": {
                **candidate,
                "catalogue_id": catalogue_id,
            },
            "candidates": candidates,
        }

    def _unresolved(
        self,
        mention: Any,
        reason: str,
    ) -> dict[str, Any]:

        mention.canonical_name = None
        mention.canonical_id = None
        mention.linking_status = "unresolved"
        mention.candidates = []

        return {
            "status": "unresolved",
            "mention": getattr(mention, "text", ""),
            "candidates": [],
            "reason": reason,
        }

    def resolve_many(self, mentions: list[Any]) -> dict[str, Any]:

        results = []

        summary = {
            "total": len(mentions),
            "linked": 0,
            "ambiguous": 0,
            "unresolved": 0,
        }

        for mention in mentions:
            result = self.resolve(mention)
            results.append(result)
            summary[result["status"]] += 1

        return {
            "summary": summary,
            "results": results,
        }

    def close(self) -> None:
        if self.driver is not None:
            self.driver.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
