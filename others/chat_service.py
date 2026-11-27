import threading
import secrets
from dataclasses import dataclass, field

from answer_api import AnswerAPIError, api_config, chat_completion
from recipe_store import RecipeStoreError, excluded_ingredients, find_recipes, store_config


@dataclass
class Conversation:
    recipe_name: str | None = None
    exclusions: list = field(default_factory=list)
    history: list = field(default_factory=list)
    selected_recipe: dict | None = None
    pending_choice: dict | None = None


class ChatService:
    """웹 세션별 문맥을 관리하고 외부 API로 질문 분석과 답변 생성을 요청합니다."""

    def __init__(self):
        self.status = "loading"
        self.error = None
        self.lock = threading.Lock()

    def initialize(self):
        # 실제 연결은 첫 질문에서 확인합니다. 여기서는 환경 변수 설정 여부만 봅니다.
        try:
            api_config()
            store_config()
            self.status = "ready"
        except (AnswerAPIError, RecipeStoreError) as error:
            self.error = str(error)
            self.status = "error"

    def reply(self, question, conversation):
        from .rag_flow import understand_question

        analysis = understand_question(
            question, conversation.recipe_name,
            conversation.exclusions, history=conversation.history,
            selected_recipe=conversation.selected_recipe["data"] if conversation.selected_recipe else None,
        )
        name, exclusions = analysis["recipe_name"], analysis["exclude_ingredients"]
        conversation.pending_choice = None
        result = {"analysis": analysis, "candidate_count": 0, "recipes": [], "filter_log": []}
        if name is None:
            result["answer"] = "어떤 요리가 궁금한가요? 요리 이름을 하나 알려주세요."
            return result
        candidates = find_recipes(name)
        result["candidate_count"] = len(candidates)
        for number, recipe in enumerate(candidates, 1):
            blocked = excluded_ingredients(recipe, exclusions)
            result["filter_log"].append({"candidate": number, "excluded": blocked})
            if not blocked:
                result["recipes"].append({"candidate": number, "data": recipe})

        history = conversation.history
        if (name != conversation.recipe_name or set(exclusions) != set(conversation.exclusions)
                or analysis["condition_mode"] == "replace"):
            history = []
            conversation.selected_recipe = None
        if not candidates:
            result["answer"] = f"아직 '{name}' 레시피가 없어요. 다른 요리를 물어봐 주세요."
            conversation.recipe_name = None
            conversation.exclusions = []
            conversation.history = []
            conversation.selected_recipe = None
            return result
        if not result["recipes"]:
            result["answer"] = "요청하신 재료 제외 조건에 맞는 레시피가 저장되어 있지 않아요."
            history = []
            conversation.selected_recipe = None
        else:
            selected = next((entry for entry in result["recipes"]
                             if entry == conversation.selected_recipe), None)
            if selected:
                result["recipes"] = [selected]
            elif len(result["recipes"]) > 1:
                conversation.selected_recipe = None
                result["answer"] = "조건에 맞는 레시피가 여러 개예요. 사용할 레시피를 하나 선택해 주세요."
                result["answer_format"] = "choices"
                result["choice_token"] = secrets.token_urlsafe(18)
                conversation.pending_choice = {"result": result, "question": question}
                conversation.recipe_name = name
                conversation.exclusions = exclusions
                conversation.history = history
                return result
            else:
                conversation.selected_recipe = result["recipes"][0]
            conversation.history = history
            return self.finish_answer(question, result, conversation)
        conversation.recipe_name = name
        conversation.exclusions = exclusions
        conversation.history = history
        return result

    def finish_answer(self, question, result, conversation):
        from .rag_flow import build_rag_messages, format_step_answer

        analysis = result["analysis"]
        if analysis["response_type"] == "steps":
            result["answer"], result["step_recipes"] = format_step_answer(result["recipes"])
            result["answer_format"] = "steps"
        else:
            messages = build_rag_messages(question, [r["data"] for r in result["recipes"]],
                                          conversation.history, analysis["exclude_ingredients"])
            result["answer"] = chat_completion(messages)
            result["answer_format"] = "text"
        if not result["answer"]:
            raise ValueError("답변이 비어 있습니다. 질문을 다시 보내주세요.")
        conversation.recipe_name = analysis["recipe_name"]
        conversation.exclusions = analysis["exclude_ingredients"]
        conversation.selected_recipe = result["recipes"][0]
        conversation.history = (conversation.history + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": result["answer"]},
        ])[-4:]
        return result

    def select(self, choice_token, candidate, conversation):
        pending = conversation.pending_choice
        if not pending or pending["result"]["choice_token"] != choice_token:
            raise ValueError("이 선택 목록은 만료됐어요. 다시 질문해 주세요.")
        selected = next((entry for entry in pending["result"]["recipes"]
                         if entry["candidate"] == candidate), None)
        if selected is None:
            raise ValueError("선택 가능한 후보가 아닙니다.")
        # 현재 세션의 검색 후보만 선택할 수 있습니다. 클라이언트의 레시피 내용은 받지 않습니다.
        result = {**pending["result"], "recipes": [selected]}
        result.pop("choice_token", None)
        conversation.history = []
        result = self.finish_answer(pending["question"], result, conversation)
        conversation.pending_choice = None
        return result
