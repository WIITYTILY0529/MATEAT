"""Domain tools: model plans actions; Python validates all state-changing operations."""

from copy import deepcopy
from abc import ABC, abstractmethod
from urllib.parse import quote
from uuid import uuid4

from .models import DomainError, Execution, Intent, PendingChange, RecipeDetail, Session, ToolTrace
from .repository import RecipeRepository
from .quality import SourceGate
from .context import repository_catalog
from . import rules


class ToolExecutor(ABC):
    def __init__(self, repository: RecipeRepository, *, source_gate: SourceGate):
        self.repository = repository
        self.source_gate = source_gate

    @abstractmethod
    def execute(self, intent: Intent, session: Session) -> Execution: ...

    @abstractmethod
    def _guard_recipe(self, session: Session, recipe: dict): ...

    def context(self, session: Session, message: str = "") -> dict:
        profile = rules.profile_data(self.repository,session.user_id)
        preferred=[r["recipe_id"] for r in session.recent_recommendations[:10]]
        if session.selected_recipe:preferred.insert(0,session.selected_recipe["id"])
        recipes,recipe_scope=repository_catalog(self.repository,"recipes",message,limit=40,preferred=preferred,keys=("id","title","title_en"))
        ingredient_ids=[i["ingredient_id"] for i in (session.selected_recipe or {}).get("ingredients",[])]
        ingredients,ingredient_scope=repository_catalog(self.repository,"ingredients",message,limit=80,preferred=ingredient_ids,keys=("id","name","aliases","allergens"))
        compact_state=session.model_dump(exclude={"user_id","id","history","selected_recipe","pending","recent_recommendations"})
        compact_state["recent_recommendations"]=[{k:r[k] for k in ("recipe_id","title") if k in r} for r in session.recent_recommendations[:10]]
        selected=session.selected_recipe
        compact_state["selected_recipe"] = {"id":selected["id"],"title":selected["title"],"version":selected["version"],
            "ingredients":[{"ingredient_id":i["ingredient_id"],"name":i["name"]} for i in selected["ingredients"][:100]]} if selected else None
        compact_state["pending"]=session.pending.model_dump(exclude={"proposed_recipe"}) if session.pending else None
        return {
            "profile": {k: profile.get(k) for k in ("skill_level", "preferences", "favorite_foods", "excluded_allergens", "dietary_restrictions", "preferred_max_minutes", "other_preferences")},
            "recipe_catalog": recipes,
            "ingredient_catalog": ingredients,
            "catalog_scope": {"recipes":recipe_scope,"ingredients":ingredient_scope},
            "session": compact_state,
            "recent_conversation": [{"role":m["role"],"content":m["content"][:2000]} for m in session.history[-8:]],
            "supported": {"quantity_check": session.use_fridge, "servings_conversion": False, "nutrition_calculation": False},
        }


    @staticmethod
    def _selected(session: Session) -> dict:
        if session.selected_recipe is None:
            raise DomainError("먼저 요리할 레시피를 선택해 주세요.")
        return session.selected_recipe

    @staticmethod
    def _clear_selection(session: Session):
        session.selected_recipe = None
        session.current_step_index = None
        session.cooking_status = "idle"
        session.cooking_run_id = None
        session.last_feedback = {}
        session.pending = None
        session.confirmed_changes = []


    def _refresh_inventory(self, session: Session):
        if session.selected_recipe is None:
            return
        recipe = session.selected_recipe
        fresh = rules.recipe_view(self.repository.get_recipe_view(recipe["id"], user_id=session.user_id, use_fridge=session.use_fridge),use_fridge=session.use_fridge)
        statuses = {i["ingredient_id"]: i for i in fresh["ingredients"]}
        for item in recipe["ingredients"]:
            original = statuses.get(item["ingredient_id"])
            # Replacement ingredients require their own inventory lookup in a future DB
            # adapter. Do not mark an unknown replacement as available.
            item["inventory_status"] = original["inventory_status"] if original else "not_checked"
            item["actions"] = deepcopy(original["actions"]) if original else []
        recipe["use_fridge"] = session.use_fridge
        recipe["inventory_summary"] = {
            "matched_count": sum(i["inventory_status"] == "in_fridge" for i in recipe["ingredients"]) if session.use_fridge else None,
            "total_count": len(recipe["ingredients"]), "quantity_checked": False,
        }

    def _set_fridge(self, intent: Intent, session: Session) -> Execution:
        if intent.use_fridge is None:
            raise DomainError("냉장고 사용을 켤까요, 끌까요?")
        session.use_fridge = intent.use_fridge
        session.pending = None
        session.recent_recommendations = []
        self._refresh_inventory(session)
        return Execution(kind="settings", message=f"냉장고 사용을 {'켰습니다' if session.use_fridge else '껐습니다'}.",
                         data={"use_fridge": session.use_fridge, "recipe": session.selected_recipe})

    def _start(self, intent: Intent, session: Session) -> Execution:
        recipe = self._selected(session)
        if session.cooking_status != "ready":
            raise DomainError("시작할 준비가 된 레시피를 선택해 주세요. 진행 중이라면 현재 단계를 확인할 수 있습니다.")
        if session.pending:
            raise DomainError("먼저 제안된 재료 변경을 적용하거나 취소해 주세요.")
        self._refresh_inventory(session)
        self._guard_recipe(session, recipe)
        if session.use_fridge and any(i["required"] and i.get("inventory_status") != "in_fridge" for i in recipe["ingredients"]):
            raise DomainError("부족한 필수 재료가 있습니다. 재료를 준비한 뒤 시작해 주세요. 냉장고 확인을 사용하지 않으려면 명시적으로 꺼 주세요.")
        session.cooking_status = "cooking"
        session.cooking_run_id = str(uuid4())
        session.last_feedback = {}
        session.current_step_index = 0
        return self._step_result(session)

    def _step_result(self, session: Session) -> Execution:
        recipe = self._selected(session)
        self._guard_recipe(session, recipe)
        if session.current_step_index is None:
            raise DomainError("아직 조리를 시작하지 않았습니다. '요리 시작'이라고 해 주세요.")
        step = recipe["steps"][session.current_step_index]
        return Execution(kind="cooking_step", message=f"{step['order']}/{len(recipe['steps'])}단계: {step['instruction']}", data={
            "current_step": step, "step_count": len(recipe["steps"]),
            "status": session.cooking_status, "preparation": recipe.get("preparation", []),
            "confirmed_changes": session.confirmed_changes,
        }, traces=[ToolTrace(name="get_cooking_progress")])

    def _require_cooking(self, session: Session):
        self._selected(session)
        if session.cooking_status != "cooking" or session.current_step_index is None:
            raise DomainError("현재 진행 중인 요리가 없습니다. 먼저 레시피를 선택하고 조리를 시작해 주세요.")

    def _next(self, intent: Intent, session: Session) -> Execution:
        self._require_cooking(session)
        if session.current_step_index >= len(session.selected_recipe["steps"]) - 1:
            raise DomainError("마지막 단계입니다. 조리를 마쳤다면 '요리 완료'라고 해 주세요.")
        session.current_step_index += 1
        return self._step_result(session)

    def _previous(self, intent: Intent, session: Session) -> Execution:
        self._require_cooking(session)
        if session.current_step_index == 0:
            raise DomainError("첫 번째 단계입니다. 이전 단계는 없습니다.")
        session.current_step_index -= 1
        return self._step_result(session)

    def _repeat(self, intent: Intent, session: Session) -> Execution:
        return self._step_result(session)

    def _finish(self, intent: Intent, session: Session) -> Execution:
        self._require_cooking(session)
        if session.current_step_index != len(session.selected_recipe["steps"]) - 1:
            raise DomainError("아직 마지막 단계에 도달하지 않았습니다. 현재 단계를 확인해 주세요.")
        if session.pending:
            raise DomainError("확인 대기 중인 재료 변경을 적용하거나 취소해 주세요.")
        session.cooking_status = "completed"
        return Execution(kind="completed", message="조리가 완료됐습니다. 별점·메모·체감 난이도를 남기거나 레시피를 저장할 수 있습니다. 냉장고 재고는 변경하지 않았습니다.",
                         data={"recipe_id": session.selected_recipe["id"], "inventory_changed": False})

    def _ask_recipe(self, intent: Intent, session: Session) -> Execution:
        recipe = self._selected(session)
        if intent.excluded_allergens is not None:
            session.excluded_allergens = intent.excluded_allergens
        self._guard_recipe(session, recipe)
        if intent.recipe_id and intent.recipe_id != recipe["id"]:
            raise DomainError("현재 선택한 메뉴와 질문의 메뉴가 다릅니다. 먼저 어떤 레시피인지 선택해 주세요.")
        if not intent.question:
            raise DomainError("레시피의 어떤 부분이 궁금한지 알려 주세요.")
        step = recipe["steps"][session.current_step_index] if session.current_step_index is not None else None
        return Execution(kind="answer", message="", needs_answer=True, data={
            "question": intent.question, "recipe": recipe, "current_step": step,
            "confirmed_changes": session.confirmed_changes,
        }, traces=[ToolTrace(name="get_selected_recipe")])

    def _ingredient(self, intent: Intent, session: Session) -> dict:
        recipe = self._selected(session)
        if not intent.ingredient_id:
            raise DomainError("어떤 재료인지 알려 주세요.")
        for item in recipe["ingredients"]:
            if item["ingredient_id"] == intent.ingredient_id:
                return item
        raise DomainError("현재 레시피에 해당 재료가 없거나 이미 생략했습니다.")

    def _verified_substitutions(self, intent: Intent, session: Session) -> list[dict]:
        rows = self.repository.find_substitutions(
            session.selected_recipe["id"], intent.ingredient_id,
            user_id=session.user_id, use_fridge=session.use_fridge,
        )
        return [r for r in rows if not set(session.excluded_allergens).intersection(r.get("replacement_allergens", []))]


    def _substitute(self, intent: Intent, session: Session) -> Execution:
        self._ingredient(intent, session)
        rows = self._verified_substitutions(intent, session)
        if intent.replacement_ingredient_id:
            rows = [r for r in rows if r["replacement_ingredient_id"] == intent.replacement_ingredient_id]
        # Only a reviewed recipe snapshot may replace the current cooking procedure.
        applicable = [r for r in rows if r.get("reviewed_recipe")]
        if not applicable:
            return Execution(kind="no_verified_substitution", message="이 레시피에 적용할 수 있는 검증된 대체 조리법이 없습니다. 재료를 준비하거나 다른 메뉴를 선택해 주세요.",
                             data={"substitutions": rows}, traces=[ToolTrace(name="find_substitutions", arguments={"ingredient_id": intent.ingredient_id, "use_fridge": session.use_fridge})])
        if len(applicable) != 1:
            raise DomainError("사용할 대체 재료를 하나 선택해 주세요.")
        if session.cooking_status != "ready":
            raise DomainError("대체 재료 적용은 조리 시작 전에만 지원합니다.")
        row = applicable[0]
        proposed = deepcopy(row["reviewed_recipe"])
        RecipeDetail.model_validate(proposed)
        if proposed["id"] != session.selected_recipe["id"] or proposed["version"] != session.selected_recipe["version"]:
            raise DomainError("대체 조리법의 원본 버전이 일치하지 않습니다.")
        self._guard_recipe(session, proposed)
        session.pending = PendingChange(kind="substitute", ingredient_id=intent.ingredient_id,
                                        replacement_ingredient_id=row["replacement_ingredient_id"],
                                        proposed_recipe=proposed, explanation="검증된 대체 조리법을 적용합니다.")
        return Execution(kind="confirmation", message="대체 재료와 검증된 조리 단계를 적용할까요?", data={"substitution": row})

    def _confirm(self, intent: Intent, session: Session) -> Execution:
        pending = session.pending
        if pending is None or pending.proposed_recipe is None:
            raise DomainError("확인 대기 중인 변경이 없습니다. 원하는 작업을 구체적으로 알려 주세요.")
        session.selected_recipe = deepcopy(pending.proposed_recipe)
        self._guard_recipe(session, session.selected_recipe)
        session.confirmed_changes.append(pending.model_dump(exclude={"proposed_recipe"}))
        session.pending = None
        self._refresh_inventory(session)
        if session.selected_recipe.get("quality_assessment"):
            session.selected_recipe["quality_assessment"]["scope"] = "original_recipe_before_confirmed_user_changes"
        return Execution(kind="recipe_changed", message="재료 변경을 적용했습니다. 원본 레시피는 유지됩니다.",
                         data={"recipe": session.selected_recipe, "confirmed_changes": session.confirmed_changes})

    def _cancel(self, intent: Intent, session: Session) -> Execution:
        session.pending = None
        return Execution(kind="cancelled", message="확인 대기 중인 재료 변경을 취소했습니다.")

    def _shop(self, intent: Intent, session: Session) -> Execution:
        item = self._ingredient(intent, session)
        return Execution(kind="shopping_link", message=f"{item['name']} 구매 검색 링크입니다. 구매나 결제는 실행하지 않았습니다.",
                         data={"ingredient_id": item["ingredient_id"], "url": "https://search.shopping.naver.com/search/all?query=" + quote(item["name"])})

    def _save_recipe(self, intent: Intent, session: Session) -> Execution:
        recipe = self._selected(session)
        if session.pending:
            raise DomainError("제안된 재료 변경을 적용하거나 취소한 뒤 저장해 주세요.")
        payload = {"recipe": deepcopy(recipe), "note": intent.comment,
                   "confirmed_changes": deepcopy(session.confirmed_changes)}
        return Execution(kind="saved_recipe", message="현재 레시피와 확정한 변경 사항을 레시피북에 저장했습니다.",
                         data={"recipe_id": recipe["id"]}, effects=[{"type": "save_recipe", "payload": payload}],
                         traces=[ToolTrace(name="save_recipe", arguments={"recipe_id": recipe["id"]})])

    def _feedback(self, intent: Intent, session: Session) -> Execution:
        recipe = self._selected(session)
        if session.cooking_status != "completed" or not session.cooking_run_id:
            raise DomainError("조리를 완료한 뒤 평가를 남길 수 있습니다.")
        fields = {k: getattr(intent, k) for k in ("rating", "comment", "perceived_difficulty") if getattr(intent, k) is not None}
        if not fields:
            raise DomainError("별점(1~5), 메모, 또는 쉬워요·딱 좋아요·어려워요 평가를 알려 주세요.")
        session.last_feedback.update(fields)
        payload = {"recipe_id": recipe["id"], "recipe_version": recipe["version"],
                   "cooking_run_id": session.cooking_run_id, **session.last_feedback}
        return Execution(kind="feedback_saved", message="조리 평가를 저장했습니다. 별점과 체감 난이도는 별도 항목으로 기록합니다.",
                         data={"feedback": payload}, effects=[{"type": "feedback", "payload": payload}],
                         traces=[ToolTrace(name="record_feedback", arguments=fields)])

    def _clarify(self, intent: Intent, session: Session) -> Execution:
        return Execution(kind="clarification", message=intent.clarification or "원하는 요리나 작업을 조금 더 구체적으로 알려 주세요.")
