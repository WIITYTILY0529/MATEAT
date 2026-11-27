"""Typed, DB-neutral data boundaries. Validation is not real-world verification."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .models import RecipeDetail


class OpenData(BaseModel):
    model_config = ConfigDict(extra="allow", allow_inf_nan=False)


class UserProfile(OpenData):
    id: str = Field(min_length=1)
    skill_level: Literal["beginner", "intermediate", "advanced"]
    available_tools: list[str]
    excluded_allergens: list[str]
    preferences: list[str] = Field(default_factory=list)
    favorite_foods: list[str] = Field(default_factory=list)


class PantryItem(OpenData):
    ingredient_id: str = Field(min_length=1)
    quantity: float = Field(ge=0)
    unit: str = Field(min_length=1, pattern=r"\S")

    @field_validator("quantity", mode="before")
    @classmethod
    def reject_boolean_quantity(cls, value):
        if isinstance(value, bool):
            raise ValueError("A pantry quantity must be numeric")
        return value


class UserContext(UserProfile):
    pantry: list[PantryItem]


class CandidateReference(OpenData):
    recipe_id: str = Field(min_length=1, max_length=200)


class SearchCandidate(OpenData):
    recipe_id: str
    title: str
    estimated_minutes: int = Field(gt=0)
    difficulty: Literal["beginner", "intermediate", "advanced"]
    missing_ingredient_ids: list[str] | None
    unknown_ingredient_ids: list[str] | None = None
    preference_matches: list[str]
    reasons: list[str]
    quantity_checked: bool = False
    required_servings: int | None = Field(default=None, ge=1, le=100)
    use_fridge: bool
    data_type: str


class ConfirmedChange(OpenData):
    kind: Literal["skip", "substitute"]
    ingredient_id: str
    replacement_ingredient_id: str | None = None
    explanation: str


class SavePayload(OpenData):
    recipe: RecipeDetail
    note: str | None = Field(default=None, max_length=2000)
    confirmed_changes: list[ConfirmedChange]


class FeedbackPayload(OpenData):
    recipe_id: str
    recipe_version: int = Field(ge=1)
    cooking_run_id: str
    rating: int | None = Field(default=None, ge=1, le=5, strict=True)
    perceived_difficulty: Literal["easy", "just_right", "hard"] | None = None
    comment: str | None = Field(default=None, max_length=2000)


class ConsumePayload(OpenData):
    run_id: str = Field(min_length=1, max_length=100)
    items: list[PantryItem] = Field(min_length=1, max_length=100)


class FridgePayload(OpenData):
    enabled: bool


def validated_effects(effects: list[dict]) -> list[dict]:
    models = {"save_recipe": SavePayload, "feedback": FeedbackPayload, 'consume_stock':ConsumePayload, 'set_workspace_fridge':FridgePayload}
    clean = []
    for effect in effects:
        if set(effect) != {"type", "payload"} or effect["type"] not in models:
            raise ValueError("Unknown persistence effect contract")
        payload = models[effect["type"]].model_validate(effect["payload"])
        clean.append({"type":effect["type"],"payload":payload.model_dump(mode="json",exclude_unset=True)})
    return clean
