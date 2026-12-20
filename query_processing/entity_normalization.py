
from __future__ import annotations

import json
import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz, process

from .schemas import EntityMention

logger = logging.getLogger(__name__)


def _clean_text(value: str) -> str:
    """Standardize text for comparison without changing the original mention."""
    value = unicodedata.normalize("NFKC", str(value))
    value = value.casefold().strip()
    value = re.sub(r"[\u2018\u2019]", "'", value)
    value = re.sub(r"[\u2010-\u2015]", "-", value)
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"\s*-\s*", "-", value)
    value = re.sub(r"[.,;:]+$", "", value)
    return value


def _canonical_type(label: str | None) -> str | None:
    """Map NER labels and catalogue types to comparable biomedical types."""
    if not label:
        return None

    value = re.sub(r"[^A-Z0-9]+", "_", str(label).upper()).strip("_")

    mapping = {
        "GENE": "GENE",
        "GENE_PRODUCT": "GENE",
        "GENE_OR_GENE_PRODUCT": "GENE",
        "PROTEIN": "GENE",
        "CHEMICAL": "CHEMICAL",
        "DRUG": "CHEMICAL",
        "COMPOUND": "CHEMICAL",
        "DISEASE": "DISEASE",
        "DISORDER": "DISEASE",
        "SPECIES": "SPECIES",
        "ORGANISM": "SPECIES",
        "VARIANT": "VARIANT",
        "GENETIC_VARIANT": "VARIANT",
        "CELLLINE": "CELL_LINE",
        "CELL_LINE": "CELL_LINE",
    }

    return mapping.get(value, value)


def load_catalogue(path: str | Path) -> list[dict[str, Any]]:
    """Load a local JSON biomedical terminology catalogue."""
    catalogue_path = Path(path)

    if not catalogue_path.exists():
        raise FileNotFoundError(
            f"Biomedical catalogue not found: {catalogue_path.resolve()}"
        )

    with catalogue_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, list):
        raise ValueError("Biomedical catalogue must contain a JSON list.")

    return data


class EntityNormalizer:
    """Biomedical entity normalization and catalogue-based entity linking.

    Supported catalogue fields:
      id: canonical identifier
      name: preferred biomedical name
      type: biomedical entity type
      synonyms: optional list of alternative names
      source: optional terminology/database name

    Fuzzy suggestions are not automatically accepted by default.
    """

    def __init__(
        self,
        aliases: dict[str, str] | None = None,
        fuzzy_threshold: float = 90.0,
        ambiguity_margin: float = 3.0,
        max_candidates: int = 5,
        auto_link_exact: bool = True,
        auto_link_fuzzy: bool = False,
        require_type_match: bool = True,
    ):
        self.aliases = {
            _clean_text(alias): str(canonical).strip()
            for alias, canonical in (aliases or {}).items()
            if str(alias).strip() and str(canonical).strip()
        }

        self.fuzzy_threshold = float(fuzzy_threshold)
        self.ambiguity_margin = float(ambiguity_margin)
        self.max_candidates = max(1, int(max_candidates))
        self.auto_link_exact = bool(auto_link_exact)
        self.auto_link_fuzzy = bool(auto_link_fuzzy)
        self.require_type_match = bool(require_type_match)

        if not 0 <= self.fuzzy_threshold <= 100:
            raise ValueError("fuzzy_threshold must be between 0 and 100.")

        if self.ambiguity_margin < 0:
            raise ValueError("ambiguity_margin cannot be negative.")

    def _prepare_catalogue(
        self,
        catalogue: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Validate and expand catalogue records into searchable names."""
        prepared: list[dict[str, Any]] = []

        for record in catalogue:
            if not isinstance(record, dict):
                continue

            canonical_id = record.get("id")
            name = record.get("name")

            if canonical_id is None or not name:
                continue

            synonyms = record.get("synonyms", [])
            if isinstance(synonyms, str):
                synonyms = [synonyms]

            names = [str(name), *[
                str(item) for item in synonyms if item
            ]]

            for synonym in names:
                cleaned = _clean_text(synonym)

                if not cleaned:
                    continue

                prepared.append({
                    "id": str(canonical_id),
                    "name": str(name).strip(),
                    "type": _canonical_type(record.get("type")),
                    "source": record.get("source"),
                    "matched_synonym": synonym,
                    "search_name": cleaned,
                })

        return prepared

    def _type_is_compatible(
        self,
        mention: EntityMention,
        record: dict[str, Any],
    ) -> bool:
        mention_type = _canonical_type(mention.label)
        candidate_type = record.get("type")

        if not mention_type or not candidate_type:
            return not self.require_type_match

        return mention_type == candidate_type

    def _candidate_dict(
        self,
        record: dict[str, Any],
        score: float,
        match_method: str,
    ) -> dict[str, Any]:
        return {
            "canonical_id": record["id"],
            "canonical_name": record["name"],
            "entity_type": record.get("type"),
            "source": record.get("source"),
            "matched_synonym": record.get("matched_synonym"),
            "similarity": round(float(score), 2),
            "match_method": match_method,
        }

    def normalize_mentions(
        self,
        mentions: list[EntityMention],
        catalogue: list[dict[str, Any]] | None = None,
    ) -> list[EntityMention]:
        """Normalize mentions and optionally link them to a catalogue."""
        for mention in mentions:
            original = mention.text.strip()
            cleaned = _clean_text(original)

            alias_name = self.aliases.get(cleaned)

            mention.canonical_name = (
                alias_name if alias_name else original
            )
            mention.canonical_id = None
            mention.candidates = []

            if alias_name:
                mention.linking_status = "alias_normalized"
            else:
                mention.linking_status = "unresolved"

        if catalogue is not None:
            return self.suggest_from_catalogue(mentions, catalogue)

        return mentions

    def suggest_from_catalogue(
        self,
        mentions: list[EntityMention],
        catalogue: list[dict[str, Any]],
    ) -> list[EntityMention]:
        """Rank catalogue candidates and link only sufficiently supported matches."""
        prepared = self._prepare_catalogue(catalogue)

        if not prepared:
            logger.warning("No valid biomedical catalogue records found.")
            return mentions

        searchable_names = list(dict.fromkeys(
            item["search_name"] for item in prepared
        ))

        records_by_name: dict[str, list[dict[str, Any]]] = {}

        for item in prepared:
            records_by_name.setdefault(
                item["search_name"], []
            ).append(item)

        for mention in mentions:
            query = _clean_text(
                mention.canonical_name or mention.text
            )

            if not query:
                continue

            # First search for exact preferred-name or synonym matches.
            exact_records = [
                record
                for record in prepared
                if record["search_name"] == query
                and self._type_is_compatible(mention, record)
            ]

            if exact_records:
                candidates = self._rank_records(
                    exact_records,
                    score=100.0,
                    match_method="exact_name_or_synonym",
                )
            else:
                # Fuzzy search is performed only after exact matching fails.
                matches = process.extract(
                    query,
                    searchable_names,
                    scorer=fuzz.WRatio,
                    limit=self.max_candidates * 3,
                    score_cutoff=self.fuzzy_threshold,
                )

                fuzzy_records: list[dict[str, Any]] = []

                for matched_name, score, _ in matches:
                    for record in records_by_name[matched_name]:
                        if self._type_is_compatible(mention, record):
                            copied = dict(record)
                            copied["_score"] = float(score)
                            fuzzy_records.append(copied)

                fuzzy_records.sort(
                    key=lambda item: item["_score"],
                    reverse=True,
                )

                candidates = self._deduplicate_candidates(
                    fuzzy_records
                )[:self.max_candidates]

                candidates = [
                    self._candidate_dict(
                        record,
                        record["_score"],
                        "fuzzy_name_match",
                    )
                    for record in candidates
                ]

            mention.candidates = candidates

            if not candidates:
                mention.linking_status = "unresolved"
                continue

            # Different catalogue records with the same preferred name
            # can represent different entities.
            distinct_ids = {
                candidate["canonical_id"]
                for candidate in candidates
            }

            top_score = candidates[0]["similarity"]

            if len(distinct_ids) > 1:
                second_score = next(
                    (
                        candidate["similarity"]
                        for candidate in candidates[1:]
                        if candidate["canonical_id"]
                        != candidates[0]["canonical_id"]
                    ),
                    None,
                )

                if (
                    second_score is not None
                    and top_score - second_score
                    <= self.ambiguity_margin
                ):
                    mention.linking_status = "ambiguous"
                    continue

            exact_match = (
                candidates[0]["match_method"]
                == "exact_name_or_synonym"
            )

            if exact_match and self.auto_link_exact:
                mention.canonical_id = candidates[0]["canonical_id"]
                mention.canonical_name = candidates[0]["canonical_name"]
                mention.linking_status = "linked"

            elif (
                not exact_match
                and self.auto_link_fuzzy
                and top_score >= self.fuzzy_threshold
            ):
                mention.canonical_id = candidates[0]["canonical_id"]
                mention.canonical_name = candidates[0]["canonical_name"]
                mention.linking_status = "linked"

            else:
                mention.linking_status = "candidate_found"

        return mentions

    def _rank_records(
        self,
        records: list[dict[str, Any]],
        score: float,
        match_method: str,
    ) -> list[dict[str, Any]]:
        """Convert exact records to ranked candidate dictionaries."""
        unique: dict[str, dict[str, Any]] = {}

        for record in records:
            candidate = self._candidate_dict(
                record,
                score,
                match_method,
            )
            unique[candidate["canonical_id"]] = candidate

        return list(unique.values())[:self.max_candidates]

    def _deduplicate_candidates(
        self,
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Keep the best-scoring synonym match for each canonical ID."""
        unique: dict[str, dict[str, Any]] = {}

        for record in records:
            canonical_id = record["id"]

            if (
                canonical_id not in unique
                or record["_score"] > unique[canonical_id]["_score"]
            ):
                unique[canonical_id] = record

        return sorted(
            unique.values(),
            key=lambda item: item["_score"],
            reverse=True,
        )
