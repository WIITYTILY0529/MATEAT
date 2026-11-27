"""Versioned experimental policy. Scores express ranking rules, never probabilities."""

import math
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RankingPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    version: str
    calibrated: bool = False
    quality_weights: dict[str, float]
    personalization_weights: dict[str, float]
    combined_weights: dict[str, float]
    minimum_quality: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_weights(self):
        expected = {
            "quality_weights": {"provenance", "claim_support", "consistency", "commercial_transparency"},
            "personalization_weights": {"ingredient_presence", "skill_fit", "explicit_preferences", "time_preference", "season", "organic_trend"},
            "combined_weights": {"quality", "personalization"},
        }
        for field, keys in expected.items():
            values = getattr(self, field)
            if set(values) != keys or any(not math.isfinite(v) or v < 0 for v in values.values()):
                raise ValueError(f"Invalid policy dimensions: {field}")
            if not math.isclose(sum(values.values()), 1, abs_tol=1e-10):
                raise ValueError(f"Weights must sum to one: {field}")
        return self

    @classmethod
    def load(cls, path: str | Path | None = None):
        # App resources must remain visible when /app/data is a mounted volume.
        path = Path(path) if path else Path(__file__).with_name("quality_policy.json")
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
