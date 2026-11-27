"""Domain tools: model plans actions; Python validates all state-changing operations."""

from copy import deepcopy
from urllib.parse import quote
from uuid import uuid4

from .models import DomainError, Execution, Intent, PendingChange, RecipeDetail, Session, ToolTrace
from .repository import RecipeRepository, SKILL_LEVELS
from .quality import SourceGate
from .ranking import Ranker
from .boundaries import CandidateReference
from .commands import validate_interpreted_command
from .context import repository_catalog
from . import rules
from .quantities import load_pantry, plan_quantities


class ToolExecutor:
    def __init__(self, repository: RecipeRepository, *, ranking_mode: str = "baseline", allow_development_recipes: bool = True, source_gate: SourceGate | None = None):
        self.repository = repository
        if ranking_mode not in {"baseline", "weighted"}:
            raise ValueError("Unknown ranking mode")
        self.ranking_mode = ranking_mode
        self.allow_development_recipes = allow_development_recipes
        self.source_gate = source_gate or SourceGate()
        self.ranker = Ranker(self.source_gate.policy)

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

    def execute(self, intent: Intent, session: Session) -> Execution:
        slot_actions = {
            "recipe_id": {"select", "ask_recipe"}, "recommendation_number": {"select"},
            "ingredient_id": {"ingredient_options", "skip", "substitute", "shop"},
            "replacement_ingredient_id": {"substitute"},
            "max_minutes": {"search", "select"}, "use_fridge": {"search", "select", "set_fridge"},
            "required_servings": {"search"}, "include_missing": {"search"}, "max_difficulty": {"search", "select"},
            "excluded_allergens": {"search", "select", "ask_recipe"}, "query": {"search"},
            "question": {"ask_recipe"}, "rating": {"feedback"}, "comment": {"feedback", "save_recipe"},
            "perceived_difficulty": {"feedback"}, "clarification": {"clarify"},
            "reset_constraints": {"search"}, "prefer_quick": {"search"},
        }
        for field, allowed in slot_actions.items():
            value = getattr(intent, field)
            if value is not None and value != Intent.model_fields[field].default and intent.action not in allowed:
                raise DomainError("한 번에 처리할 작업과 조건이 명확하지 않습니다. 메뉴 검색·설정 변경·조리 요청을 나누어 알려 주세요.")
        if intent.excluded_allergens:
            known = {a for i in self.repository.get_ingredient_catalog() for a in i["allergens"]}
            if not set(intent.excluded_allergens) <= known:
                raise DomainError("지원하지 않는 알레르기 제외 조건입니다. 해당 조건은 확인이 필요합니다.")
        profile=rules.profile_data(self.repository,session.user_id)
        known={a for i in self.repository.get_ingredient_catalog() for a in i["allergens"]}
        if not (set(profile["excluded_allergens"])|set(session.excluded_allergens))<=known:
            raise DomainError("프로필·세션에 지원하지 않는 알레르기 조건이 있습니다. 조건 확인이 필요합니다.")
        if intent.use_fridge is not None and intent.action not in {"search", "select", "set_fridge"}:
            raise DomainError("먼저 냉장고 ON/OFF 설정을 변경한 뒤 원하는 작업을 요청해 주세요.")
        handler = getattr(self, "_" + intent.action)
        try:
            intent = validate_interpreted_command(intent)
            if intent.action in {"ask_recipe","start","next","previous","repeat","finish","skip","substitute","confirm","save_recipe","ingredient_options","shop"}:
                self._guard_recipe(session,self._selected(session))
            return handler(intent, session)
        except KeyError:
            raise DomainError("해당 레시피나 재료를 찾을 수 없습니다. 목록에서 다시 골라 주세요.") from None
        except ValueError:
            raise DomainError("지원하지 않는 조건이나 데이터 형식입니다. 조건을 확인해 주세요.") from None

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

    def _search(self, intent: Intent, session: Session) -> Execution:
        if intent.reset_constraints:
            session.max_minutes = None
            session.max_difficulty = None
            session.excluded_allergens = []
            session.prefer_quick = False
        if intent.prefer_quick is not None:
            session.prefer_quick = intent.prefer_quick
        if intent.use_fridge is not None:
            session.use_fridge = intent.use_fridge
        if intent.max_minutes is not None:
            session.max_minutes = intent.max_minutes
        if intent.max_difficulty is not None:
            session.max_difficulty = intent.max_difficulty
        if intent.excluded_allergens is not None:
            session.excluded_allergens = intent.excluded_allergens
        arguments = {
            "max_minutes": session.max_minutes, "use_fridge": session.use_fridge,
            "include_missing": intent.include_missing, "max_difficulty": session.max_difficulty,
            "excluded_allergens": tuple(session.excluded_allergens), "query": intent.query,
        }
        pantry = None
        if intent.required_servings is not None:
            if not session.use_fridge:
                raise DomainError("인분별 수량을 확인하려면 냉장고 재료 확인을 켜 주세요.")
            pantry = load_pantry(self.repository, session.user_id)
        rows = self.repository.search_recipes(session.user_id, **arguments)
        if intent.required_servings is not None:
            arguments["required_servings"] = intent.required_servings
        accepted = []
        excluded = []
        profile = rules.profile_data(self.repository, session.user_id)
        for supplied in rows:
            recipe_id = "unknown"
            try:
                recipe_id = CandidateReference.model_validate(supplied).recipe_id
                recipe = rules.recipe_view(self.repository.get_recipe_view(recipe_id,user_id=session.user_id,use_fridge=session.use_fridge),use_fridge=session.use_fridge)
                if recipe["id"]!=recipe_id:raise ValueError("Adapter recipe ID mismatch")
                clean, assessment = self.source_gate.prepare(recipe)
                if assessment.status != "accept" and not (self.allow_development_recipes and assessment.status == "development_only"):
                    excluded.append({"recipe_id":recipe_id,"status":assessment.status,"reasons":assessment.reasons})
                    continue
                rules.guard_recipe(session,clean,profile,allow_development=self.allow_development_recipes)
                row = rules.candidate(clean,session,profile,include_missing=intent.include_missing,query=intent.query)
                if pantry is not None:
                    plan = plan_quantities(clean, pantry, servings=intent.required_servings)
                    required = [item for item in plan["items"] if item["required"]]
                    if not required or any(item["status"] != "sufficient" for item in required):
                        excluded.append({"recipe_id": recipe_id, "status": "exclude", "reasons": ["required_quantity_unconfirmed"]})
                        continue
                    row["required_servings"] = intent.required_servings
                    row["quantity_checked"] = True
                    row["reasons"].append(f"필수 재료 {intent.required_servings}인분 수량 충족")
                row["quality_assessment"] = assessment.model_dump(mode="json",exclude={"evidence"})
                row["ranking"] = self.ranker.score(clean,profile,assessment,use_fridge=session.use_fridge,prefer_quick=session.prefer_quick)
                if not any(r["recipe_id"]==recipe_id for r in accepted):accepted.append(row)
            except DomainError:
                excluded.append({"recipe_id":recipe_id,"status":"exclude","reasons":["constraint_violation"]})
            except (ValueError,KeyError,TypeError):
                excluded.append({"recipe_id":recipe_id,"status":"hold","reasons":["invalid_adapter_recipe"]})
        rows = self.ranker.order(accepted) if self.ranking_mode == "weighted" else sorted(accepted,key=lambda r:(len(r["missing_ingredient_ids"] or [])+len(r["unknown_ingredient_ids"] or []),-len(r["preference_matches"]),r["estimated_minutes"],r["recipe_id"]))
        session.recent_recommendations = rows
        # A recommendation query doesn't discard a cooking session, but old inventory
        # labels must be refreshed if the fridge toggle changed.
        self._refresh_inventory(session)
        session.pending = None
        if not rows:
            message = "현재 조건에 맞는 레시피가 없습니다. 제한 시간을 늘리거나 부족한 재료가 있는 후보도 확인해 볼까요?"
        else:
            message = "\n".join(
                f"{n}. {r['title']} · {r['estimated_minutes']}분 — " + "; ".join(r["reasons"])
                for n, r in enumerate(rows, 1)
            ) + "\n원하는 메뉴 번호나 이름을 알려 주세요. 재료 수량은 아직 비교하지 않았습니다."
        if intent.required_servings is not None:
            if rows:
                message = message.removesuffix(" 재료 수량은 아직 비교하지 않았습니다.")
            else:
                message = f"현재 조건에서 필수 재료 {intent.required_servings}인분의 수량을 확인한 메뉴가 없어요. 인분이나 검색 조건을 바꿔 보세요."
        return Execution(kind="recommendations", message=message, data={"recipes": rows, "conditions": arguments, "ranking_mode": self.ranking_mode,
                         "policy_version": self.source_gate.policy.version, "excluded_by_quality": excluded},
                         traces=[ToolTrace(name="search_recipes", arguments=arguments)])

    def _select(self, intent: Intent, session: Session) -> Execution:
        if session.cooking_status == "cooking":
            raise DomainError("현재 요리가 진행 중입니다. 진행 중인 요리를 마치거나 새 세션에서 다른 메뉴를 선택해 주세요.")
        recipe_id = intent.recipe_id
        if intent.recommendation_number is not None:
            index = intent.recommendation_number - 1
            if not 0 <= index < len(session.recent_recommendations):
                raise DomainError("직전 추천 목록에 해당 번호가 없습니다. 메뉴를 먼저 추천받아 주세요.")
            numbered_id = session.recent_recommendations[index]["recipe_id"]
            if recipe_id is not None and recipe_id != numbered_id:
                raise DomainError("메뉴 번호와 이름이 서로 다릅니다. 어느 메뉴인지 알려 주세요.")
            recipe_id = numbered_id
        if recipe_id is None:
            raise DomainError("어떤 메뉴를 볼까요? 메뉴 이름이나 추천 번호를 알려 주세요.")
        if intent.use_fridge is not None:
            session.use_fridge = intent.use_fridge
        if intent.max_minutes is not None:
            session.max_minutes = intent.max_minutes
        if intent.max_difficulty is not None:
            session.max_difficulty = intent.max_difficulty
        if intent.excluded_allergens is not None:
            session.excluded_allergens = intent.excluded_allergens
        recipe = rules.recipe_view(self.repository.get_recipe_view(recipe_id, user_id=session.user_id, use_fridge=session.use_fridge),use_fridge=session.use_fridge)
        if recipe["id"]!=recipe_id:raise ValueError("Adapter recipe ID mismatch")
        recipe, assessment = self.source_gate.prepare(recipe)
        if assessment.status != "accept" and not (self.allow_development_recipes and assessment.status == "development_only"):
            raise DomainError("현재 사용할 수 있도록 검토된 출처·조리 근거가 없는 레시피입니다.")
        RecipeDetail.model_validate(recipe)
        self._guard_recipe(session, recipe)
        self._clear_selection(session)
        session.selected_recipe = recipe
        session.cooking_status = "ready"
        return Execution(kind="recipe", message=self._recipe_text(recipe), data={"recipe": recipe}, traces=[
            ToolTrace(name="get_recipe_view", arguments={"recipe_id": recipe_id, "use_fridge": session.use_fridge}),
        ])

    @staticmethod
    def _recipe_text(recipe: dict) -> str:
        source_label = "출처: 더미 레시피 (실제 출처·이미지 없음)" if recipe["source"].get("kind") == "synthetic_demo" else f"출처: {recipe['source'].get('url', '확인 필요')} (등록된 원문 검토 기록 기준)"
        lines = [f"{recipe['title']} · {recipe['estimated_minutes']}분 · {recipe['servings']}인분", source_label,
                 "도구: " + ", ".join(t["name"] for t in recipe["cooking_tools"]), "재료:"]
        for item in recipe["ingredients"]:
            status = {"in_fridge": "보유", "missing": "부족", "not_checked": "보유 여부 확인 안 함"}.get(item.get("inventory_status"), "확인 필요")
            lines.append(f"- {item['name']} {item['quantity']}{item['unit']} · {status}")
        lines.append("조리 단계:")
        lines.extend(f"{s['order']}. {s['instruction']}" for s in recipe["steps"])
        lines.append("재료 수량 충족 여부는 비교하지 않았습니다. 준비되면 '요리 시작'이라고 해 주세요.")
        return "\n".join(lines)

    def _guard_recipe(self, session: Session, recipe: dict):
        rules.guard_recipe(session,recipe,rules.profile_data(self.repository,session.user_id),allow_development=self.allow_development_recipes)
        if self.source_gate.registry is not None and recipe["source"].get("kind")!="synthetic_demo":
            original=(recipe.get("quality_assessment") or {}).get("reviewed_recipe_fingerprint")
            if not original or self.source_gate.registry.status(recipe["id"],original)!="active":
                raise DomainError("원본 검토 승인이 없거나 취소·변경됐습니다. 다시 검토된 레시피를 선택해 주세요.")
            if self.source_gate.max_review_age_days is not None:
                from datetime import datetime
                reviewed=(recipe.get("quality_assessment") or {}).get("reviewed_at")
                age=(self.source_gate.now()-datetime.fromisoformat(reviewed)).total_seconds()/86400 if reviewed else -1
                if age<0 or age>self.source_gate.max_review_age_days:raise DomainError("원본 검토 유효기간이 지났습니다. 재검토가 필요합니다.")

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

    def _ingredient_options(self, intent: Intent, session: Session) -> Execution:
        item = self._ingredient(intent, session)
        rows = self._verified_substitutions(intent, session)
        options = ["shop"] + (["skip"] if item.get("can_skip") and item.get("skip_effects") else [])
        if rows:
            options.append("substitute")
        message = f"{item['name']} 재료의 구매 검색을 안내할 수 있습니다."
        if "skip" in options:
            message += " 이 레시피에서는 생략도 가능합니다. 생략하려면 해당 재료를 '생략해 줘'라고 말해 주세요."
        if not rows:
            message += " 검증된 대체 재료 정보는 없습니다."
        return Execution(kind="ingredient_options", message=message, data={"ingredient": item, "options": options, "substitutions": rows},
                         traces=[ToolTrace(name="find_substitutions", arguments={"recipe_id": session.selected_recipe["id"], "ingredient_id": intent.ingredient_id, "use_fridge": session.use_fridge})])

    def _skip(self, intent: Intent, session: Session) -> Execution:
        item = self._ingredient(intent, session)
        if session.cooking_status == "completed":
            raise DomainError("완료된 요리의 재료는 변경할 수 없습니다.")
        effects = item.get("skip_effects")
        if not item.get("can_skip") or not effects:
            raise DomainError("이 재료의 생략과 조리 단계 변경을 뒷받침하는 정보가 없습니다.")
        proposed = deepcopy(session.selected_recipe)
        proposed["ingredients"] = [i for i in proposed["ingredients"] if i["ingredient_id"] != item["ingredient_id"]]
        proposed["preparation"] = [p for p in proposed.get("preparation", []) if p["id"] not in effects.get("remove_preparation_ids", [])]
        overrides = effects.get("step_overrides", {})
        if not set(overrides) <= {s["id"] for s in proposed["steps"]}:
            raise DomainError("생략 규칙의 단계 정보가 올바르지 않습니다.")
        for step in proposed["steps"]:
            step["instruction"] = overrides.get(step["id"], step["instruction"])
        RecipeDetail.model_validate(proposed)
        session.pending = PendingChange(kind="skip", ingredient_id=item["ingredient_id"], proposed_recipe=proposed,
                                        explanation=f"{item['name']}를 생략하고 준비 목록과 조리 설명을 변경합니다.")
        return Execution(kind="confirmation", message=session.pending.explanation + " 적용할까요?", data={"pending": session.pending.model_dump(exclude={"proposed_recipe"})})

    def _substitute(self, intent: Intent, session: Session) -> Execution:
        self._ingredient(intent, session)
        rows = self._verified_substitutions(intent, session)
        if intent.replacement_ingredient_id:
            rows = [r for r in rows if r["replacement_ingredient_id"] == intent.replacement_ingredient_id]
        # Current seed has only unverified examples. Do not synthesize a new cooking
        # procedure. A future verified rule must supply a reviewed recipe snapshot.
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
