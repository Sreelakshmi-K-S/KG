from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import yaml


@dataclass(frozen=True)
class AppConfig:
    raw: dict[str, Any]

    @property
    def ner(self) -> dict[str, Any]:
        return self.raw.get("ner", {})

    @property
    def linking(self) -> dict[str, Any]:
        return self.raw.get("entity_linking", {})

    @property
    def complexity(self) -> dict[str, Any]:
        return self.raw.get("complexity", {})


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {config_path.resolve()}"
        )
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError("config.yaml must contain a YAML mapping.")
    return AppConfig(raw=data)
