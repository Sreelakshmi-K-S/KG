
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from .biomedical_ner import BiomedicalNER
from .complexity_analysis import QueryComplexityAnalyzer
from .entity_normalization import EntityNormalizer, load_catalogue
from .graph_entity_resolver import GraphEntityResolver
from .intent_detection import IntentDetector
from .preprocessing import QueryPreprocessor
from .schemas import BiomedicalQuery

logger = logging.getLogger(__name__)


class QueryProcessor:

    def __init__(
        self,
        config: dict[str, Any],
        disable_ner: bool = False,
    ):

        self.config = config
        self.preprocessor = QueryPreprocessor()
        self.disable_ner = disable_ner

        self.ner = (
            None
            if disable_ner
            else BiomedicalNER(config.get("ner", {}))
        )

        linking = config.get("entity_linking", {})
        self.linking_enabled = linking.get("enabled", True)

        self.normalizer = EntityNormalizer(
            aliases=linking.get("aliases", {}),
            fuzzy_threshold=linking.get(
                "fuzzy_suggestion_threshold", 90.0
            ),
            ambiguity_margin=linking.get(
                "ambiguity_margin", 3.0
            ),
            max_candidates=linking.get("max_candidates", 5),
            auto_link_exact=linking.get("auto_link_exact", True),
            auto_link_fuzzy=linking.get("auto_link_fuzzy", False),
            require_type_match=linking.get(
                "require_type_match", True
            ),
        )

        self.catalogue = None
        catalogue_path = linking.get("catalogue_path")

        if self.linking_enabled and catalogue_path:
            self.catalogue = load_catalogue(Path(catalogue_path))

        self.intent_detector = IntentDetector()

        self.complexity_analyzer = QueryComplexityAnalyzer(
            config.get("complexity", {})
        )

        self.graph_resolver = None
        self.graph_enabled = config.get(
            "graph", {}
        ).get("enabled", False)

        if self.graph_enabled:
            self.graph_resolver = GraphEntityResolver(
                config.get("graph", {})
            )

            if not self.graph_resolver.verify_connection():
                raise ConnectionError(
                    "Could not connect to the configured Neo4j graph."
                )

    
    @staticmethod
    def detect_target_entity_types(question: str) -> list[str]:
        """
        Detect requested biomedical answer categories.
        Avoid treating the source entity 'cancer' as a
        request for disease entities.
        """

        text = question.lower()
        target_types = []

        category_patterns = {
            "Gene": [
                r"\bgenes?\b",
                r"\bgene products?\b",
            ],
            "Disease": [
                r"\bdiseases?\b",
                r"\bdisorders?\b",
            ],
            "Drug": [
                r"\bdrugs?\b",
                r"\bmedications?\b",
                r"\bchemicals?\b",
                r"\bcompounds?\b",
            ],
        }

        for category, patterns in category_patterns.items():
            if any(
                re.search(pattern, text)
                for pattern in patterns
            ):
                target_types.append(category)

        return target_types


    def process(self, question: str) -> BiomedicalQuery:

        self.preprocessor.validate(question)
        normalized = self.preprocessor.normalize(question)

        warnings = []

        if self.disable_ner:
            entities = []
            warnings.append("NER was disabled.")

        else:
            entities = self.ner.extract(normalized)

        if self.linking_enabled and not self.disable_ner:
            entities = self.normalizer.normalize_mentions(
                entities,
                catalogue=self.catalogue,
            )

        elif not self.linking_enabled:
            warnings.append("Entity normalization is disabled.")

        # Detect requested target categories.
        target_entity_types = (
            self.detect_target_entity_types(normalized)
        )

        intent = self.intent_detector.predict(normalized)

        complexity = self.complexity_analyzer.analyze(
            normalized,
            entities,
            intent,
        )

        graph_status = "not_connected"
        graph_summary = {
            "total": len(entities),
            "linked": 0,
            "ambiguous": 0,
            "unresolved": len(entities),
        }

        if self.graph_resolver is not None and entities:

            try:
                graph_result = self.graph_resolver.resolve_many(
                    entities
                )

                graph_summary = graph_result["summary"]

                if graph_summary["linked"] == graph_summary["total"]:
                    graph_status = "resolved"

                elif graph_summary["linked"] > 0:
                    graph_status = "partially_resolved"

                else:
                    graph_status = "unresolved"

            except Exception as exc:
                logger.exception("Graph entity resolution failed.")
                graph_status = "failed"
                warnings.append(
                    f"Graph entity resolution failed: {exc}"
                )

        elif self.graph_resolver is not None:
            graph_status = "no_entities"

        linked = sum(
            e.linking_status == "linked" for e in entities
        )

        linking_summary = {
            "linked": linked,
            "candidate_found": sum(
                e.linking_status == "candidate_found"
                for e in entities
            ),
            "ambiguous": sum(
                e.linking_status == "ambiguous"
                for e in entities
            ),
            "alias_normalized": sum(
                e.linking_status == "alias_normalized"
                for e in entities
            ),
            "unresolved": sum(
                e.linking_status == "unresolved"
                for e in entities
            ),
        }

        retrieval_requirements = {
            "intent": intent.intent,

            "source_entities": [
                e.canonical_name or e.text
                for e in entities
            ],

            "source_entity_ids": [
                e.canonical_id
                for e in entities
                if e.canonical_id is not None
            ],

            "target_entities": [],

            "target_entity_types": target_entity_types,

            "relationship_discovery": intent.intent in {
                "RELATIONSHIP_IDENTIFICATION",
                "MECHANISM_EXPLANATION",
                "COMPARISON",
                "ENTITY_ROLE",
                "CAUSE_OR_RISK",
            },

            "suggested_max_hops": complexity.suggested_max_hops,
            "complexity_estimate": complexity.level,
            "graph_aware_reassessment_required": True,

            "execution_status": "not_executed",

            "entity_linking": {
                "enabled": self.linking_enabled,
                "catalogue_loaded": self.catalogue is not None,
                "summary": linking_summary,
            },

            "graph_resolution": graph_summary,
        }

        if not entities and not self.disable_ner:
            warnings.append(
                "No biomedical entities were extracted."
            )

        if self.graph_resolver is None:
            warnings.append("Neo4j graph resolution is disabled.")

        elif graph_status in {
            "unresolved",
            "partially_resolved",
            "failed",
        }:
            warnings.append(
                "Some biomedical entities could not be resolved "
                "to verified graph nodes."
            )

        return BiomedicalQuery(
            original_question=question,
            normalized_question=normalized,
            entities=entities,
            intent=intent,
            complexity=complexity,
            retrieval_requirements=retrieval_requirements,
            graph_resolution_status=graph_status,
            warnings=warnings,
        )

    def close(self):
        if self.graph_resolver is not None:
            self.graph_resolver.close()
