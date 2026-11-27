"""Read-only recipe contract used by the current Supabase adapter."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class RecipeRepository(Protocol):
    def get_user_profile(self, user_id: str) -> dict: ...

    def get_recipe_catalog(self) -> list[dict]: ...

    def get_ingredient_catalog(self) -> list[dict]: ...

    def get_user_context(self, user_id: str) -> dict: ...

    def get_recipe(self, recipe_id: str) -> dict: ...


    def find_substitutions(
        self, recipe_id: str, ingredient_id: str, *, user_id: str,
        include_demo_unverified: bool = False, use_fridge: bool = True,
    ) -> list[dict]: ...

    def get_recipe_view(self, recipe_id: str, *, user_id: str, use_fridge: bool = True) -> dict: ...
