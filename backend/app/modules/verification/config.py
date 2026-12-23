"""Load confidence scoring weights from editable backend/config/scoring.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ScoringWeights:
    base_score: int = 50
    per_extra_independent_reliable_source: int = 10
    max_source_bonus: int = 30
    image_tied_bonus: int = 10
    discrepancy_penalty_medium_or_high: int = 10
    min_score: int = 0
    max_score: int = 95


def load_scoring_weights(config_path: str | Path) -> ScoringWeights:
    path = Path(config_path)
    if not path.is_file():
        return ScoringWeights()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return ScoringWeights(
            base_score=int(raw.get("base_score", 50)),
            per_extra_independent_reliable_source=int(
                raw.get("per_extra_independent_reliable_source", 10)
            ),
            max_source_bonus=int(raw.get("max_source_bonus", 30)),
            image_tied_bonus=int(raw.get("image_tied_bonus", 10)),
            discrepancy_penalty_medium_or_high=int(
                raw.get("discrepancy_penalty_medium_or_high", 10)
            ),
            min_score=int(raw.get("min_score", 0)),
            max_score=int(raw.get("max_score", 95)),
        )
    except Exception:
        return ScoringWeights()
