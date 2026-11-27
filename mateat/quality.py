"""Deterministic audit of supplied source snapshots and human review records.

This does not fetch URLs or establish real-world truth. It verifies provenance
fields, evidence span matches, reviewed recipe identity and required claims.
"""

from copy import deepcopy
from datetime import datetime
import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from .models import RecipeDetail


class ReviewContract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SourceSegment(ReviewContract):
    id: str = Field(min_length=1, max_length=100)
    kind: Literal["recipe", "advertisement", "off_topic", "instruction"]
    text: str = Field(min_length=1, max_length=40000)


class ClaimReview(ReviewContract):
    target: str = Field(min_length=1, max_length=200)
    status: Literal["supported", "contradicted", "not_checked", "source_unavailable"]
    segment_id: str | None = None
    quote: str = Field(default="", max_length=10000)


class RankingSignal(ReviewContract):
    kind: Literal["skill_fit", "season", "organic_trend"]
    score: float = Field(ge=0, le=1)
    valid_from: datetime
    valid_until: datetime
    region: str | None = None
    skill_level: Literal["beginner", "intermediate", "advanced"] | None = None
    evidence_quote: str = Field(min_length=1, max_length=3000)

    @model_validator(mode="after")
    def applicable_scope(self):
        if self.valid_from.tzinfo is None or self.valid_until.tzinfo is None or self.valid_from > self.valid_until:
            raise ValueError("Signal requires a timezone-aware validity interval")
        if self.kind == "skill_fit" and self.skill_level is None:
            raise ValueError("Skill signal requires target level")
        if self.kind != "skill_fit" and not (self.region or "").strip():
            raise ValueError("Regional signal requires region")
        return self


class SourceReview(ReviewContract):
    source_url: HttpUrl | None = None
    publisher: str | None = Field(default=None, max_length=300)
    source_type: Literal["primary", "ai_summary"] = "primary"
    retrieved_at: datetime
    published_at: datetime | None = None
    reviewer_id: str | None = Field(default=None, max_length=200)
    reviewed_at: datetime | None = None
    recipe_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    commercial_status: Literal["disclosed", "suspected", "not_observed", "unknown"] = "unknown"
    disclosure_segment_id: str | None = None
    disclosure_quote: str | None = Field(default=None, max_length=3000)
    origin_group_id: str | None = Field(default=None, max_length=300)
    segments: list[SourceSegment] = Field(default_factory=list, max_length=80)
    claims: list[ClaimReview] = Field(default_factory=list, max_length=150)
    ranking_signals: list[RankingSignal] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def validate_review(self):
        if len({s.id for s in self.segments}) != len(self.segments):
            raise ValueError("Segment IDs must be unique")
        if len({c.target for c in self.claims}) != len(self.claims):
            raise ValueError("Claim targets must be unique")
        signal_keys = [(s.kind, s.region, s.skill_level) for s in self.ranking_signals]
        if len(set(signal_keys)) != len(signal_keys):
            raise ValueError("Duplicate ranking signal scope")
        if sum(len(s.text) for s in self.segments) > 120000:
            raise ValueError("Source snapshot is too large")
        for value in (self.retrieved_at, self.published_at, self.reviewed_at):
            if value is not None and value.tzinfo is None:
                raise ValueError("Source dates require timezone information")
        return self


class ReviewRequest(ReviewContract):
    recipe: RecipeDetail
    source_review: SourceReview | None = None


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


def public_recipe(recipe: dict) -> dict:
    """Allow-listed DTO; raw documents and adapter diagnostics never enter prompts."""
    fields = {"id", "title", "title_en", "version", "servings", "estimated_minutes", "difficulty", "tags", "source", "tool_ids", "ingredients", "steps", "preparation", "cooking_tools", "data_type", "use_fridge", "inventory_summary"}
    clean = {k: deepcopy(v) for k, v in recipe.items() if k in fields}
    clean["source"] = {k: v for k, v in clean["source"].items() if k in {"kind", "url", "display_label", "image_url"}}
    ingredient_fields = {"ingredient_id", "name", "quantity", "unit", "required", "allergens", "can_skip", "skip_note", "skip_effects", "inventory_status", "actions"}
    clean["ingredients"] = [{k: v for k, v in item.items() if k in ingredient_fields} for item in clean["ingredients"]]
    clean["steps"] = [{k: v for k, v in step.items() if k in {"id", "order", "instruction"}} for step in clean["steps"]]
    if "preparation" in clean:
        clean["preparation"] = [{k: v for k, v in p.items() if k in {"id", "ingredient_id", "instruction"}} for p in clean["preparation"]]
    return clean


def fingerprint(recipe: dict) -> str:
    # Include every field that may affect cooking, constraints, labels or ranking.
    # Inventory flags, derived audit results and raw review packets are not recipe content.
    fields = ("id", "version", "title", "servings", "estimated_minutes", "difficulty", "tags", "tool_ids", "source", "steps", "preparation")
    content = {key: deepcopy(recipe.get(key)) for key in fields}
    content["ingredients"] = [
        {k: deepcopy(v) for k, v in item.items() if k not in {"inventory_status", "actions"}}
        for item in recipe.get("ingredients", [])
    ]
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def expected_claims(recipe: dict) -> dict[str, str]:
    def quantity(value):
        return format(value, "g") if isinstance(value, (int, float)) else str(value)
    claims = {"title": recipe["title"]}
    if recipe.get('servings') is not None:
        claims['servings'] = f"{recipe['servings']}인분"
    if recipe.get('estimated_minutes') is not None:
        claims['estimated_minutes'] = f"{quantity(recipe['estimated_minutes'])}분"
    for item in recipe["ingredients"]:
        amount = item.get('amount_raw') or (f"{quantity(item['quantity'])}{item['unit']}" if item.get('quantity') is not None and item.get('unit') else '분량 미상')
        claims["ingredient:" + item["ingredient_id"]] = f"{item['name']} {amount}"
        if item.get("can_skip"):
            note=item.get("skip_note")
            effects=item.get("skip_effects")
            if not isinstance(note,str) or not note.strip() or not isinstance(effects,dict):
                raise ValueError("Skippable ingredients need explicit change evidence")
            claims["skip_permission:"+item["ingredient_id"]]=note
            for step_id,text in effects.get("step_overrides",{}).items():
                if not isinstance(text,str) or not text.strip():raise ValueError("Empty changed step")
                claims[f"skip_step:{item['ingredient_id']}:{step_id}"]=text
    for step in recipe["steps"]:
        claims["step:" + step["id"]] = step["instruction"]
    return claims


class SourceGate:
    """Registry context for v3 evidence checks; no numerical ranking policy."""
    version = "source-review-v1"

    def __init__(self, *, registry=None):
        self.registry = registry
