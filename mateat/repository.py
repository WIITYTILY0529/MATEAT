"""Read-only dummy repository; public methods are the future DB adapter boundary."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Protocol, runtime_checkable


DEFAULT_SEED = Path(__file__).resolve().parents[1] / "data" / "seed.json"
SKILL_LEVELS = {"beginner": 0, "intermediate": 1, "advanced": 2}


@runtime_checkable
class RecipeRepository(Protocol):
    def get_user_profile(self, user_id: str) -> dict: ...

    def get_recipe_catalog(self) -> list[dict]: ...

    def get_ingredient_catalog(self) -> list[dict]: ...

    def get_user_context(self, user_id: str) -> dict: ...

    def get_recipe(self, recipe_id: str) -> dict: ...

    def search_recipes(
        self, user_id: str, *, max_minutes: int | None = None,
        include_missing: bool = False, max_difficulty: str | None = None,
        excluded_allergens: tuple[str, ...] = (),
        use_fridge: bool = True, query: str | None = None,
    ) -> list[dict]: ...

    def find_substitutions(
        self, recipe_id: str, ingredient_id: str, *, user_id: str,
        include_demo_unverified: bool = False, use_fridge: bool = True,
    ) -> list[dict]: ...

    def get_recipe_view(self, recipe_id: str, *, user_id: str, use_fridge: bool = True) -> dict: ...


class DocumentRepository:
    """Neutral in-memory adapter; has no file path or synthetic-user dependency."""
    data_origin = "adapter_defined"
    user_data_kind = "adapter_defined"

    def get_context_catalog(self, kind, *, message, limit, preferred=()):
        return self._catalog_index(kind).context(message, limit=limit, preferred=preferred)

    def _catalog_index(self, kind):
        if kind not in {'recipes', 'ingredients'}:
            raise ValueError('Unknown catalog kind')
        from .catalog_query import CatalogIndex
        if kind not in self._catalog_indexes:
            rows = self.get_recipe_catalog() if kind == 'recipes' else self.get_ingredient_catalog()
            self._catalog_indexes[kind] = CatalogIndex(rows)
        return self._catalog_indexes[kind]

    def get_catalog_page(self, kind, *, query='', limit=40, cursor=None):
        return self._catalog_index(kind).page(query=query, limit=limit, cursor=cursor)

    def __init__(self, document: dict):
        self._catalog_indexes = {}
        self._data = deepcopy(document)
        self._data.setdefault("metadata", {"data_type":"unverified_external"})
        for key in ("recipes","substitutions","cooking_sessions","saved_recipes","feedback"):
            self._data.setdefault(key,[])
        self._ingredients = self._index("ingredients")
        self._tools = self._index("cooking_tools")
        self._users = self._index("users")
        self._recipes = self._index("recipes")
        self._index("substitutions")
        self._sessions = self._index("cooking_sessions")
        self._validate()

    def _index(self, collection: str) -> dict:
        rows = self._data[collection]
        indexed = {row["id"]: row for row in rows}
        if len(indexed) != len(rows):
            raise ValueError(f"Duplicate ID in {collection}")
        return indexed

    def _validate(self) -> None:
        pantry_users = set()
        for pantry in self._data["pantries"]:
            user_id = pantry["user_id"]
            if user_id not in self._users or user_id in pantry_users:
                raise ValueError(f"Invalid or duplicate pantry user: {user_id}")
            pantry_users.add(user_id)
            seen = set()
            for item in pantry["items"]:
                ingredient_id = item["ingredient_id"]
                if ingredient_id not in self._ingredients or ingredient_id in seen:
                    raise ValueError(f"Invalid or duplicate pantry ingredient: {ingredient_id}")
                seen.add(ingredient_id)
                if item["quantity"] < 0:
                    raise ValueError("Pantry quantities must be non-negative")
        for user in self._users.values():
            if user["skill_level"] not in SKILL_LEVELS:
                raise ValueError("Unknown user skill level")
            if not set(user["available_tools"]) <= self._tools.keys():
                raise ValueError("Unknown user cooking tool")
            if user["id"] not in pantry_users:
                raise ValueError("Each demo user needs an explicit pantry")
        for recipe in self._recipes.values():
            if recipe["difficulty"] not in SKILL_LEVELS or recipe["estimated_minutes"] <= 0:
                raise ValueError("Invalid recipe difficulty or time")
            if not set(recipe["tool_ids"]) <= self._tools.keys():
                raise ValueError("Unknown recipe cooking tool")
            seen = set()
            for item in recipe["ingredients"]:
                ingredient_id = item["ingredient_id"]
                if ingredient_id not in self._ingredients or ingredient_id in seen:
                    raise ValueError(f"Invalid or duplicate recipe ingredient: {ingredient_id}")
                seen.add(ingredient_id)
                if item["quantity"] <= 0 or not isinstance(item["required"], bool):
                    raise ValueError("Invalid recipe ingredient quantity or required flag")
            steps = recipe["steps"]
            if not steps or [s["order"] for s in steps] != list(range(1, len(steps) + 1)):
                raise ValueError("Recipe steps must be non-empty and ordered")
            if len({s["id"] for s in steps}) != len(steps):
                raise ValueError("Step IDs must be unique within a recipe")
        for substitution in self._data["substitutions"]:
            recipe = self._recipes[substitution["recipe_id"]]
            recipe_ingredients = {item["ingredient_id"] for item in recipe["ingredients"]}
            if substitution["original_ingredient_id"] not in recipe_ingredients:
                raise ValueError("Substitution original ingredient must belong to the recipe")
            if substitution["replacement_ingredient_id"] not in self._ingredients:
                raise ValueError("Unknown substitution replacement")
        for session in self._sessions.values():
            recipe = self._recipes[session["recipe_id"]]
            if session["user_id"] not in self._users:
                raise ValueError("Unknown session user")
            if session["recipe_version"] != recipe.get("version", 1):
                raise ValueError("Session recipe version mismatch")
            if session["current_step_id"] not in {s["id"] for s in recipe["steps"]}:
                raise ValueError("Unknown session step")
            skippable = {i["ingredient_id"] for i in recipe["ingredients"] if i.get("can_skip")}
            if not set(session["skipped_ingredient_ids"]) <= skippable:
                raise ValueError("Session skips an ingredient without explicit permission")
        for saved in self._data["saved_recipes"]:
            recipe = self._recipes[saved["recipe_id"]]
            if saved["user_id"] not in self._users or saved["recipe_version"] != recipe.get("version", 1):
                raise ValueError("Invalid saved recipe owner or version")
        for feedback in self._data["feedback"]:
            session = self._sessions[feedback["session_id"]]
            if feedback["user_id"] != session["user_id"] or feedback["recipe_id"] != session["recipe_id"]:
                raise ValueError("Feedback session mismatch")
            if type(feedback["rating"]) is not int or not 1 <= feedback["rating"] <= 5:
                raise ValueError("Rating must be an integer from 1 to 5")

    def get_metadata(self) -> dict:
        return deepcopy(self._data["metadata"])

    def get_user_profile(self, user_id: str) -> dict:
        """Profile only. Never reads pantry data."""
        return deepcopy(self._users[user_id])

    def get_profile_options(self) -> dict:
        """Public vocabulary for a profile, independent of seed user identities."""
        return {"tools": deepcopy(list(self._tools.values())),
                "allergens": sorted({a for item in self._ingredients.values() for a in item["allergens"]})}

    def get_recipe_catalog(self) -> list[dict]:
        return [
            {"id": r["id"], "title": r["title"], "title_en": r.get("title_en")}
            for r in self._recipes.values()
        ]

    def get_ingredient_catalog(self) -> list[dict]:
        return [
            {"id": i["id"], "name": i["name"], "aliases": deepcopy(i["aliases"]), "allergens": deepcopy(i["allergens"])}
            for i in self._ingredients.values()
        ]

    def get_user_context(self, user_id: str) -> dict:
        """Return a snapshot; editing it does not change the dummy source."""
        user = deepcopy(self._users[user_id])
        pantry = next(p for p in self._data["pantries"] if p["user_id"] == user_id)
        user["pantry"] = [
            {**deepcopy(item), "name": self._ingredients[item["ingredient_id"]]["name"]}
            for item in pantry["items"]
        ]
        return user

    def get_recipe_view(self, recipe_id: str, *, user_id: str, use_fridge: bool = True) -> dict:
        """Figma detail screen data. OFF means unknown, never 'missing'."""
        user = self.get_user_context(user_id) if use_fridge else self.get_user_profile(user_id)
        return self.get_recipe_view_for_profile(recipe_id, profile=user, use_fridge=use_fridge)

    def get_recipe_view_for_profile(self, recipe_id, *, profile, use_fridge=False):
        recipe = self.get_recipe(recipe_id)
        available = set()
        if use_fridge:
            available = {i["ingredient_id"] for i in profile["pantry"] if i["quantity"] > 0}
        matched = 0
        for item in recipe["ingredients"]:
            present = item["ingredient_id"] in available
            item["inventory_status"] = ("in_fridge" if present else "missing") if use_fridge else "not_checked"
            item["actions"] = []
            if use_fridge and present:
                matched += 1
            elif use_fridge:
                item["actions"].append("shop")
                if item.get("can_skip"):
                    item["actions"].append("skip")
        recipe["use_fridge"] = use_fridge
        recipe["inventory_summary"] = {
            "matched_count": matched if use_fridge else None,
            "total_count": len(recipe["ingredients"]),
            "quantity_checked": False,
        }
        return recipe

    def get_recipe(self, recipe_id: str) -> dict:
        recipe = deepcopy(self._recipes[recipe_id])
        recipe.setdefault("version", 1)
        for item in recipe["ingredients"]:
            ingredient = self._ingredients[item["ingredient_id"]]
            item["name"] = ingredient["name"]
            item["allergens"] = deepcopy(ingredient["allergens"])
        recipe["cooking_tools"] = [deepcopy(self._tools[t]) for t in recipe["tool_ids"]]
        recipe["data_type"] = recipe.get("data_type", self._data["metadata"]["data_type"])
        return recipe

    def search_recipes(
        self, user_id: str, *, max_minutes: int | None = None,
        include_missing: bool = False, max_difficulty: str | None = None,
        excluded_allergens: tuple[str, ...] = (),
        use_fridge: bool = True, query: str | None = None,
    ) -> list[dict]:
        """Filter by ingredient presence, tools, time, difficulty and demo allergen labels.

        Quantities and unit conversions are deliberately NOT checked. Missing optional
        ingredients do not block a candidate. Allergens on optional ingredients are
        conservatively treated as exclusions too; no recipe is silently modified.
        """
        user = self.get_user_context(user_id) if use_fridge else self.get_user_profile(user_id)
        return self.search_recipes_for_profile(user, max_minutes=max_minutes, include_missing=include_missing,
            max_difficulty=max_difficulty, excluded_allergens=excluded_allergens, use_fridge=use_fridge, query=query)

    def search_recipes_for_profile(self, user, *, max_minutes=None, include_missing=False,
                                   max_difficulty=None, excluded_allergens=(), use_fridge=True, query=None):
        if max_minutes is not None and (type(max_minutes) is not int or max_minutes <= 0):
            raise ValueError("max_minutes must be a positive integer")
        difficulty = user["skill_level"] if max_difficulty is None else max_difficulty
        if difficulty not in SKILL_LEVELS:
            raise ValueError("Unknown difficulty")
        excluded = set(user["excluded_allergens"]) | set(excluded_allergens)
        known = {a for item in self._ingredients.values() for a in item["allergens"]}
        if not excluded <= known:
            raise ValueError(f"Unsupported demo allergen labels: {sorted(excluded - known)}")
        available = {item["ingredient_id"] for item in user.get("pantry", []) if item["quantity"] > 0}
        candidates = []
        for recipe_id in self._recipes:
            recipe = self.get_recipe(recipe_id)
            if query and query.strip().casefold() not in (recipe["title"] + " " + recipe.get("title_en", "")).casefold():
                continue
            if max_minutes is not None and recipe["estimated_minutes"] > max_minutes:
                continue
            if SKILL_LEVELS[recipe["difficulty"]] > SKILL_LEVELS[difficulty]:
                continue
            if not set(recipe["tool_ids"]) <= set(user["available_tools"]):
                continue
            if any(excluded.intersection(item["allergens"]) for item in recipe["ingredients"]):
                continue
            missing = [
                item["ingredient_id"] for item in recipe["ingredients"]
                if use_fridge and item["required"] and item["ingredient_id"] not in available
            ]
            if missing and not include_missing:
                continue
            preference_matches = sorted(
                set(recipe["tags"]) & (set(user["preferences"]) | set(user.get("favorite_foods", [])))
            )
            reasons = [
                ("필수 재료 종류 보유" if not missing else "부족한 필수 재료 있음")
                if use_fridge else "냉장고 재료를 사용하지 않은 검색"
            ]
            reasons.append("선택한 숙련도와 조리도구 조건 충족")
            if preference_matches:
                reasons.append("예시 선호 태그 일치: " + ", ".join(preference_matches))
            candidates.append({
                "recipe_id": recipe_id, "title": recipe["title"],
                "estimated_minutes": recipe["estimated_minutes"],
                "difficulty": recipe["difficulty"],
                "missing_ingredient_ids": missing if use_fridge else None,
                "preference_matches": preference_matches,
                "reasons": reasons,
                "quantity_checked": False,
                "use_fridge": use_fridge,
                "data_type": recipe["data_type"],
            })
        # Illustrative ranking, not a learned recommender: fewer missing ingredients,
        # more matching tags, shorter cooking time, then stable recipe ID.
        return sorted(candidates, key=lambda r: (
            len(r["missing_ingredient_ids"] or []), -len(r["preference_matches"]),
            r["estimated_minutes"], r["recipe_id"],
        ))

    def find_substitutions(
        self, recipe_id: str, ingredient_id: str, *, user_id: str,
        include_demo_unverified: bool = False, use_fridge: bool = True,
    ) -> list[dict]:
        user = self.get_user_context(user_id) if use_fridge else self.get_user_profile(user_id)
        return self.find_substitutions_for_profile(recipe_id, ingredient_id, profile=user,
            include_demo_unverified=include_demo_unverified, use_fridge=use_fridge)

    def find_substitutions_for_profile(self, recipe_id, ingredient_id, *, profile,
                                       include_demo_unverified=False, use_fridge=True):
        recipe = self.get_recipe(recipe_id)
        if ingredient_id not in {i["ingredient_id"] for i in recipe["ingredients"]}:
            raise ValueError("Ingredient does not belong to this recipe")
        user = profile
        available = {i["ingredient_id"] for i in user.get("pantry", []) if i["quantity"] > 0}
        matches = []
        for row in self._data["substitutions"]:
            if row["recipe_id"] != recipe_id or row["original_ingredient_id"] != ingredient_id:
                continue
            if row["review_status"] != "verified":
                if not (include_demo_unverified and row["review_status"] == "demo_unverified"):
                    continue
            ingredient = self._ingredients[row["replacement_ingredient_id"]]
            if set(user["excluded_allergens"]) & set(ingredient["allergens"]):
                continue
            matches.append({
                **deepcopy(row), "replacement_name": ingredient["name"],
                "replacement_allergens": deepcopy(ingredient["allergens"]),
                "in_pantry": ingredient["id"] in available if use_fridge else None,
            })
        return matches

    def list_saved_recipes(self, user_id: str) -> list[dict]:
        self._users[user_id]
        return [
            {**deepcopy(row), "recipe": self.get_recipe(row["recipe_id"])}
            for row in self._data["saved_recipes"] if row["user_id"] == user_id
        ]

    def list_seed_saved_recipes(self, user_id: str) -> list[dict]:
        """Development-only examples, not part of the real DB adapter contract."""
        return self.list_saved_recipes(user_id)

    def get_cooking_session(self, session_id: str, *, user_id: str) -> dict:
        session = self._sessions[session_id]
        if session["user_id"] != user_id:
            raise KeyError(session_id)
        result = deepcopy(session)
        recipe = self.get_recipe(session["recipe_id"])
        result["current_step"] = next(s for s in recipe["steps"] if s["id"] == session["current_step_id"])
        result["step_count"] = len(recipe["steps"])
        result["caption"] = result["current_step"]["instruction"]
        result["data_type"] = self._data["metadata"]["data_type"]
        return result


class DummyRepository(DocumentRepository):
    """Explicit development adapter. Real adapters need not inherit this class."""
    data_origin = "synthetic_demo"
    user_data_kind = "synthetic_demo"

    def __init__(self, seed_path: str | Path = DEFAULT_SEED):
        super().__init__(json.loads(Path(seed_path).read_text(encoding="utf-8")))
