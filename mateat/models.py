"""Validated intent, session, tool and HTTP contracts."""

from typing import Any, Literal
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Intent(Contract):
    """Exactly one explicit user action; interpret, never invent missing slots."""

    action: Literal[
        "search", "select", "ask_recipe", "start", "next", "previous", "repeat",
        "finish", "skip", "substitute", "confirm", "cancel", "save_recipe",
        "feedback", "set_fridge", "shop", "ingredient_options", "clarify", "prepare", "consume",
    ]
    recipe_id: str | None = None
    recommendation_number: int | None = Field(default=None, ge=1)
    ingredient_id: str | None = None
    replacement_ingredient_id: str | None = None
    max_minutes: int | None = Field(default=None, ge=1, le=1440)
    use_fridge: bool | None = None
    include_missing: bool = False
    required_servings: int | None = Field(default=None, ge=1, le=100, strict=True)
    max_difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    excluded_allergens: list[str] | None = None
    query: str | None = None
    question: str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)
    perceived_difficulty: Literal["easy", "just_right", "hard"] | None = None
    clarification: str | None = None
    excluded_ingredients: list[str] | None = None
    exclude_mode: Literal['replace', 'keep', 'add', 'remove'] = 'keep'
    prepare_ingredient_id: str | None = None
    checked: bool | None = None
    consumption_ingredient_ids: list[str] | None = None
    reset_constraints: bool = False
    prefer_quick: bool | None = None


class PendingChange(Contract):
    kind: Literal["skip", "substitute"]
    ingredient_id: str
    replacement_ingredient_id: str | None = None
    proposed_recipe: dict[str, Any] | None = None
    explanation: str
    review_event_key: str | None = None


class Session(Contract):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    version: int = 0
    use_fridge: bool = True
    excluded_allergens: list[str] = Field(default_factory=list)
    max_minutes: int | None = None
    max_difficulty: str | None = None
    prefer_quick: bool = False
    recent_recommendations: list[dict[str, Any]] = Field(default_factory=list)
    selected_recipe: dict[str, Any] | None = None
    current_step_index: int | None = None
    cooking_status: Literal["idle", "ready", "cooking", "completed"] = "idle"
    cooking_run_id: str | None = None
    last_feedback: dict[str, Any] = Field(default_factory=dict)
    confirmed_changes: list[dict[str, Any]] = Field(default_factory=list)
    pending: PendingChange | None = None
    history: list[dict[str, str]] = Field(default_factory=list)
    prepared_ingredient_ids: list[str] = Field(default_factory=list)
    excluded_ingredients: list[str] = Field(default_factory=list)
    choice_token: str | None = None

    @model_validator(mode="after")
    def consistent_state(self):
        if self.selected_recipe is not None:
            RecipeDetail.model_validate(self.selected_recipe)
        if self.cooking_status!="idle" and self.selected_recipe is None:raise ValueError("Cooking state needs a selected recipe")
        if self.current_step_index is not None:
            if self.selected_recipe is None or not 0<=self.current_step_index<len(self.selected_recipe["steps"]):raise ValueError("Invalid cooking step index")
        if self.cooking_status in {"cooking","completed"} and self.current_step_index is None:raise ValueError("Cooking progress needs a step")
        if self.pending is not None:
            if self.selected_recipe is None:raise ValueError("Pending change needs a recipe")
            if self.pending.proposed_recipe is not None:RecipeDetail.model_validate(self.pending.proposed_recipe)
        return self


class Step(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    order: int = Field(ge=1)
    instruction: str = Field(min_length=1)


class RecipeDetail(BaseModel):
    model_config = ConfigDict(extra="allow", allow_inf_nan=False)
    id: str
    title: str
    version: int = Field(ge=1)
    servings: int | None = Field(default=None, ge=1)
    estimated_minutes: float | None = Field(default=None, gt=0)
    difficulty: str | None = None
    source: dict[str, Any]
    ingredients: list[dict[str, Any]]
    steps: list[Step] = Field(min_length=1)
    cooking_tools: list[dict[str, Any]]
    tool_ids: list[str]
    data_type: str

    @model_validator(mode="after")
    def check_recipe_structure(self):
        if not self.ingredients:
            raise ValueError("Recipe needs ingredients")
        ids = []
        for item in self.ingredients:
            IngredientDetail.model_validate(item)
            ids.append(item["ingredient_id"])
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate recipe ingredient")
        if [s.order for s in self.steps] != list(range(1, len(self.steps) + 1)) or len({s.id for s in self.steps}) != len(self.steps):
            raise ValueError("Recipe steps must have unique IDs and sequential order")
        return self


class CookingRunRecord(Contract):
    run_id: str = Field(min_length=1, max_length=100)
    session_id: str = Field(min_length=1, max_length=100)
    recipe: RecipeDetail
    completed_at: AwareDatetime | None = None
    provenance: Literal['recorded_completion', 'legacy_current_session']
    feedback: dict[str, Any] | None = None


class IngredientDetail(BaseModel):
    model_config = ConfigDict(extra="allow", allow_inf_nan=False)
    ingredient_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1)
    required: bool = Field(strict=True)
    allergens: list[str]

    @field_validator("quantity",mode="before")
    @classmethod
    def numeric_quantity(cls,value):
        if isinstance(value,bool):raise ValueError("Boolean is not a quantity")
        return value


class ToolTrace(Contract):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class Execution(Contract):
    kind: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    traces: list[ToolTrace] = Field(default_factory=list)
    effects: list[dict[str, Any]] = Field(default_factory=list)
    needs_answer: bool = False


class ChatRequest(Contract):
    message: str = Field(min_length=1, max_length=4000)
    request_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=100)
    expected_version: int | None = Field(default=None, ge=0)


class ChatResponse(Contract):
    session_id: str
    version: int
    message: str
    kind: str
    data: dict[str, Any]
    tool_trace: list[ToolTrace]
    # "openai" remains readable only for pre-migration saved responses.
    model_mode: Literal["miwork", "openai", "test_double", "deterministic"]
    input_mode: Literal["chat", "action"] = "chat"
    trace: dict[str, Any] = Field(default_factory=dict)


class DomainError(Exception):
    """User-visible business-rule error, safe to display."""


class SessionNotFound(Exception):
    pass


class VersionConflict(Exception):
    pass


class ModelUnavailable(Exception):
    pass


class ConfigurationError(Exception):
    pass
