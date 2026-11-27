"""Closed command contracts shared by UI actions and interpreted user requests."""
from typing import Annotated, Literal, Union
from pydantic import Field, model_validator
from .models import Contract, Intent


class SearchCommand(Contract):
    action: Literal["search"]
    max_minutes: int | None = Field(default=None, ge=1, le=1440)
    use_fridge: bool | None = None
    include_missing: bool = False
    required_servings: int | None = Field(default=None, ge=1, le=100, strict=True)
    max_difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    excluded_allergens: list[str] | None = None
    query: str | None = Field(default=None, max_length=100)
    reset_constraints: bool = False
    prefer_quick: bool | None = None
    excluded_ingredients: list[str] | None = Field(default=None, max_length=100)
    exclude_mode: Literal['replace', 'keep', 'add', 'remove'] = 'keep'


class SelectCommand(Contract):
    action: Literal["select"]
    recipe_id: str | None = Field(default=None, min_length=1, max_length=200)
    recommendation_number: int | None = Field(default=None, ge=1)
    use_fridge: bool | None = None
    max_minutes: int | None = Field(default=None, ge=1, le=1440)
    max_difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    excluded_allergens: list[str] | None = None

    @model_validator(mode="after")
    def target(self):
        if self.recipe_id is None and self.recommendation_number is None:
            raise ValueError("Selection needs a recipe ID or recommendation number")
        return self


class NavigationCommand(Contract):
    action: Literal["start", "next", "previous", "repeat", "finish", "confirm", "cancel"]


class IngredientCommand(Contract):
    action: Literal["skip", "shop", "ingredient_options"]
    ingredient_id: str = Field(min_length=1, max_length=200)


class SubstituteCommand(Contract):
    action: Literal["substitute"]
    ingredient_id: str = Field(min_length=1, max_length=200)
    replacement_ingredient_id: str | None = Field(default=None, min_length=1, max_length=200)


class FridgeCommand(Contract):
    action: Literal["set_fridge"]
    use_fridge: bool


class SaveCommand(Contract):
    action: Literal["save_recipe"]
    comment: str | None = Field(default=None, max_length=2000)


class FeedbackCommand(Contract):
    action: Literal["feedback"]
    rating: int | None = Field(default=None, ge=1, le=5, strict=True)
    perceived_difficulty: Literal["easy", "just_right", "hard"] | None = None
    comment: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def explicit_value(self):
        if self.rating is None and self.perceived_difficulty is None and not (self.comment or "").strip():
            raise ValueError("Feedback needs an explicit value")
        return self


class PrepareCommand(Contract):
    action: Literal['prepare']
    prepare_ingredient_id: str = Field(min_length=1, max_length=200)
    checked: bool


class ConsumeCommand(Contract):
    action: Literal['consume']
    consumption_ingredient_ids: list[str] = Field(min_length=1, max_length=100)


Command = Annotated[Union[SearchCommand, SelectCommand, NavigationCommand, IngredientCommand,
                         SubstituteCommand, FridgeCommand, SaveCommand, FeedbackCommand,
                         PrepareCommand, ConsumeCommand], Field(discriminator="action")]


class ActionRequest(Contract):
    command: Command
    request_id: str = Field(min_length=1, max_length=100)
    expected_version: int | None = Field(default=None, ge=0)

    def intent(self) -> Intent:
        return Intent.model_validate(self.command.model_dump())


def validate_interpreted_command(intent: Intent) -> Intent:
    """Retain the LLM's single-tool schema but apply action-specific contracts."""
    if intent.action in {"ask_recipe", "clarify"}:
        return intent
    from pydantic import TypeAdapter
    # Only non-default slots are meaningful. Invalid slot combinations are still
    # rejected by the shared executor, including explicitly supplied false values.
    values = intent.model_dump(exclude_defaults=True)
    command = TypeAdapter(Command).validate_python(values)
    return Intent.model_validate(command.model_dump())
