
from __future__ import annotations

import logging
from typing import Any

from .schemas import EntityMention

logger = logging.getLogger(__name__)


def _canonical_label(raw_label: str) -> str:
    label = raw_label.upper().replace("B-", "").replace("I-", "")
    label = label.replace("-", "_").replace(" ", "_")

    mapping = {
        "GENE": "GENE_OR_GENE_PRODUCT",
        "GENE_OR_GENE_PRODUCT": "GENE_OR_GENE_PRODUCT",
        "CHEMICAL": "CHEMICAL",
        "DISEASE": "DISEASE",
        "SPECIES": "SPECIES",
        "VARIANT": "VARIANT",
        "CELLLINE": "CELL_LINE",
        "CELL_LINE": "CELL_LINE",
    }

    return mapping.get(label, label)


class BiomedicalNER:
    """Lazy-loaded Hugging Face biomedical NER adapter."""

    def __init__(self, settings: dict[str, Any]):
        self.settings = settings
        self._pipeline = None

    def _load(self) -> None:
        if self._pipeline is not None:
            return

        try:
            import torch
            from transformers import AutoTokenizer, pipeline
        except ImportError as exc:
            raise RuntimeError(
                "NER dependencies are missing. "
                "Run: pip install -r requirements.txt"
            ) from exc

        requested_device = str(
            self.settings.get("device", "auto")
        ).lower()

        if requested_device == "auto":
            device = 0 if torch.cuda.is_available() else -1

        elif requested_device == "cuda":
            if not torch.cuda.is_available():
                raise RuntimeError(
                    "NER device is configured as 'cuda', "
                    "but CUDA is unavailable. "
                    "Set ner.device to 'cpu' or 'auto' in config.yaml."
                )
            device = 0

        elif requested_device == "cpu":
            device = -1

        else:
            raise ValueError(
                "ner.device must be one of: auto, cpu, cuda."
            )

        model_id = self.settings.get(
            "model_id",
            "quorumbio/biomedical-ner-gene-chemical-disease-species",
        )

        max_length = int(self.settings.get("max_length", 512))

        # Load tokenizer explicitly and configure a valid maximum length.
        tokenizer_kwargs = {}

        revision = self.settings.get("revision")
        if revision:
            tokenizer_kwargs["revision"] = revision

        if self.settings.get("local_files_only", False):
            tokenizer_kwargs["local_files_only"] = True

        tokenizer = AutoTokenizer.from_pretrained(
            model_id,
            model_max_length=max_length,
            **tokenizer_kwargs,
        )

        kwargs = {
            "task": "token-classification",
            "model": model_id,
            "tokenizer": tokenizer,
            "aggregation_strategy": self.settings.get(
                "aggregation_strategy", "simple"
            ),
            "device": device,
        }

        if revision:
            kwargs["revision"] = revision

        if self.settings.get("local_files_only", False):
            kwargs["model_kwargs"] = {"local_files_only": True}

        logger.info(
            "Loading biomedical NER checkpoint: %s",
            model_id,
        )

        self._pipeline = pipeline(**kwargs)

        logger.info(
            "Biomedical NER model loaded successfully. Device: %s",
            "CUDA" if device == 0 else "CPU",
        )

    def extract(self, text: str) -> list[EntityMention]:
        if not text or not text.strip():
            return []

        self._load()

        threshold = float(
            self.settings.get("score_threshold", 0.50)
        )

        raw_predictions = self._pipeline(text)

        mentions: list[EntityMention] = []

        seen: set[
            tuple[str, str, int | None, int | None]
        ] = set()

        for item in raw_predictions:

            score = float(item.get("score", 0.0))

            if score < threshold:
                continue

            surface = str(
                item.get("word", "")
            ).strip()

            if not surface:
                continue

            raw_label = str(
                item.get(
                    "entity_group",
                    item.get("entity", "UNKNOWN"),
                )
            )

            label = _canonical_label(raw_label)

            start = item.get("start")
            end = item.get("end")

            key = (
                surface.casefold(),
                label,
                start,
                end,
            )

            if key in seen:
                continue

            seen.add(key)

            mentions.append(
                EntityMention(
                    text=surface,
                    label=label,
                    start=int(start) if start is not None else None,
                    end=int(end) if end is not None else None,
                    confidence=score,
                )
            )

        return sorted(
            mentions,
            key=lambda entity: (
                entity.start
                if entity.start is not None
                else 10**12,
                entity.end
                if entity.end is not None
                else 10**12,
            ),
        )
