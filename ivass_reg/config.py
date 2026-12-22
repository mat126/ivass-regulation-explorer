"""Configuration files in config/."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    settings: dict
    taxonomy: dict
    keywords: dict

    @property
    def topic_ids(self) -> list[str]:
        return [m["id"] for m in self.taxonomy["macro_topics"]]


def load_config(config_dir) -> Config:
    d = Path(config_dir)
    read = lambda name: json.loads((d / name).read_text(encoding="utf-8"))  # noqa: E731
    cfg = Config(read("settings.json"), read("taxonomy.json"), read("keywords_it.json"))
    unknown = set(cfg.keywords["topics"]) - set(cfg.topic_ids)
    if unknown:
        raise ValueError(f"keywords_it.json: topics not in taxonomy.json: {sorted(unknown)}")
    return cfg
