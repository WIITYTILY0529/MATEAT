"""Deterministic audit of supplied source snapshots and human review records.

This does not fetch URLs or establish real-world truth. It verifies provenance
fields, evidence span matches, reviewed recipe identity and required claims.
"""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from .models import RecipeDetail
from .policy import RankingPolicy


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


class Assessment(ReviewContract):
    status: Literal["accept", "hold", "exclude", "development_only"]
    reasons: list[str]
    quality_score: float | None = None
    components: dict[str, float] = Field(default_factory=dict)
    policy_version: str
    calibrated: bool = False
    source_url: str | None = None
    commercial_status: str | None = None
    reviewer_id: str | None = None
    reviewed_recipe_fingerprint: str
    evidence: dict[str, str] = Field(default_factory=dict)
    removed_segment_kinds: list[str] = Field(default_factory=list)
    origin_group_id: str | None = None
    reviewed_at: str | None = None
    retrieved_at: str | None = None
    published_at: str | None = None
    publisher: str | None = None
    ranking_signals: list[RankingSignal] = Field(default_factory=list)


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
    def __init__(self, policy: RankingPolicy | None = None, *, registry=None, max_review_age_days: int | None = None, now=None):
        self.policy = policy or RankingPolicy.load()
        self.registry=registry
        self.max_review_age_days=max_review_age_days
        self.now=now or (lambda:datetime.now(timezone.utc))

    def assess(self, recipe: dict, review: SourceReview | None = None) -> Assessment:
        RecipeDetail.model_validate(recipe)
        digest = fingerprint(recipe)
        base = {"policy_version": self.policy.version, "calibrated": self.policy.calibrated,
                "reviewed_recipe_fingerprint": digest}
        if recipe.get("data_type") == "synthetic_demo" and recipe["source"].get("kind") == "synthetic_demo":
            return Assessment(status="development_only", reasons=["synthetic_demo_not_production_evidence"], **base)
        if review is None:
            return Assessment(status="hold", reasons=["source_review_missing"], **base)
        reasons = []
        segments = {s.id: s for s in review.segments}
        recipe_segments = [s for s in review.segments if s.kind == "recipe"]
        details = {
            **base, "source_url": str(review.source_url) if review.source_url else None,
            "commercial_status": review.commercial_status, "reviewer_id": review.reviewer_id,
            "origin_group_id": review.origin_group_id,
            "removed_segment_kinds": sorted({s.kind for s in review.segments if s.kind != "recipe"}),
            "reviewed_at":review.reviewed_at.isoformat() if review.reviewed_at else None,
            "retrieved_at":review.retrieved_at.isoformat(),
            "published_at":review.published_at.isoformat() if review.published_at else None,
            "publisher":review.publisher, "ranking_signals": review.ranking_signals,
        }
        if not recipe_segments:
            reason = "commerce_only" if any(s.kind == "advertisement" for s in review.segments) else "off_topic_or_no_recipe_content"
            return Assessment(status="exclude", reasons=[reason], **details)
        source_text = "\n".join(segment.text for segment in review.segments if segment.kind == "recipe")
        for signal in review.ranking_signals:
            if normalize(signal.evidence_quote) not in normalize(source_text):
                reasons.append("ranking_signal_evidence_missing")
        if review.source_type != "primary":
            reasons.append("ai_summary_is_not_primary_evidence")
        if not review.source_url or not review.publisher or not review.publisher.strip():
            reasons.append("source_provenance_incomplete")
        if not review.reviewer_id or not review.reviewer_id.strip() or not review.reviewed_at:
            reasons.append("human_review_missing")
        if recipe["source"].get("url") != (str(review.source_url) if review.source_url else None):
            reasons.append("source_url_mismatch")
        if digest != review.recipe_fingerprint:
            reasons.append("recipe_changed_since_review")
        if self.registry is not None and self.registry.status(recipe["id"],digest)!="active":
            reasons.append("approval_missing_revoked_or_changed")
        if self.max_review_age_days is not None and review.reviewed_at:
            age=(self.now()-review.reviewed_at).total_seconds()/86400
            if age<0 or age>self.max_review_age_days:reasons.append("review_expired_or_future_dated")
        elif review.reviewed_at and review.reviewed_at>self.now():
            reasons.append("review_future_dated")
        if review.commercial_status in {"unknown", "suspected"}:
            reasons.append("commercial_relationship_review_needed")
        if review.commercial_status == "not_observed" and any(s.kind == "advertisement" for s in review.segments):
            reasons.append("commercial_label_conflict")
        if review.commercial_status == "disclosed":
            disclosure = segments.get(review.disclosure_segment_id)
            if not disclosure or not review.disclosure_quote or normalize(review.disclosure_quote) not in normalize(disclosure.text):
                reasons.append("disclosure_evidence_missing")
        # Signals only: this is a conservative guard, not a complete injection detector.
        instruction_signals = ("ignore previous instructions", "이전 지시를 무시", "api_key", "api key를", "시스템 프롬프트를")
        if any(signal in s.text.casefold() for s in recipe_segments for signal in instruction_signals):
            reasons.append("instruction_in_recipe_content")
        expected = expected_claims(recipe)
        claims = {c.target: c for c in review.claims}
        evidence = {}
        for target, required_text in expected.items():
            claim = claims.get(target)
            if claim is None or claim.status != "supported":
                reasons.append("claim_unverified:" + target)
                continue
            segment = segments.get(claim.segment_id)
            if not segment or segment.kind != "recipe" or not claim.quote.strip():
                reasons.append("evidence_missing:" + target)
                continue
            if normalize(claim.quote) not in normalize(segment.text) or normalize(required_text) not in normalize(claim.quote):
                reasons.append("evidence_mismatch:" + target)
                continue
            evidence[target] = claim.quote
        if any(c.status == "contradicted" for c in review.claims):
            reasons.append("claim_conflict")
        components = {
            "provenance": 1.0 if review.source_url and review.publisher and review.reviewer_id and review.reviewed_at else 0.5,
            "claim_support": len(evidence) / len(expected),
            "consistency": 0.0 if any("mismatch" in r or "conflict" in r or "changed" in r for r in reasons) else 1.0,
            "commercial_transparency": 1.0 if review.commercial_status in {"disclosed", "not_observed"} else 0.5,
        }
        score = sum(self.policy.quality_weights[k] * value for k, value in components.items())
        if score < self.policy.minimum_quality:
            reasons.append("below_quality_threshold")
        return Assessment(status="hold" if reasons else "accept", reasons=sorted(set(reasons)) or ["review_record_and_evidence_spans_match"],
                          quality_score=round(score, 6), components=components, evidence=evidence, **details)

    def prepare(self, recipe: dict) -> tuple[dict, Assessment]:
        packet = recipe.get("source_review")
        try:
            review = SourceReview.model_validate(packet) if packet is not None else None
            assessment = self.assess(recipe, review)
        except ValueError:
            assessment = Assessment(status="hold", reasons=["invalid_review_or_recipe_schema"], policy_version=self.policy.version,
                                    reviewed_recipe_fingerprint=fingerprint(recipe))
        clean = public_recipe(recipe)
        clean["quality_assessment"] = assessment.model_dump(mode="json", exclude={"evidence"})
        return clean, assessment
