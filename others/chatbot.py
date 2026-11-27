import json

from answer_api import AnswerAPIError, api_config, chat_completion
from .rag_flow import build_rag_messages, format_step_answer, understand_question
from recipe_store import RecipeStoreError, excluded_ingredients, find_recipes, store_config


def main():
    try:
        api_config()
        store_config()
    except (AnswerAPIError, RecipeStoreError) as error:
        print(error)
        return
    current_recipe_name = None
    current_exclusions = []
    history = []
    print("챗봇 준비 완료! 종료: 종료/exit/quit, 대화 초기화: 초기화")
    print("이 버전은 한 번에 한 요리를 Supabase에서 조회합니다.")

    while True:
        question = input("\n질문: ").strip()

        if question.casefold() in {"종료", "exit", "quit"}:
            print("챗봇을 종료합니다.")
            break

        if not question:
            continue

        if question == "초기화":
            current_recipe_name = None
            current_exclusions = []
            history.clear()
            print("현재 요리와 대화 기록을 초기화했습니다.")
            continue

        try:
            print("[1. 질문 이해] 외부 API 분석 중...")
            analysis = understand_question(
                question, current_recipe_name, current_exclusions, history=history
            )
            print(json.dumps(analysis, ensure_ascii=False, indent=2))
            name = analysis["recipe_name"]
            if name is None:
                print("[2. Supabase 조회] 요리 미지정 — 조회하지 않았습니다.")
                print("답변: 어떤 요리에 대한 질문인가요? 요리 하나를 지정해 주세요.")
                continue

            exclusions = analysis["exclude_ingredients"]
            if (name != current_recipe_name or set(exclusions) != set(current_exclusions)
                    or analysis["condition_mode"] == "replace"):
                current_recipe_name = None
                current_exclusions = []
                history.clear()
            candidates = find_recipes(name)
            print("[2. Supabase 조회] 요리명·별칭 검색")
            if not candidates:
                current_recipe_name = None
                current_exclusions = []
                history.clear()
                print("[조회 결과] 0개 — 답변 생성 LLM을 호출하지 않았습니다.")
                print(f"답변: '{name}'의 레시피가 저장되어 있지 않습니다.")
                continue

            print(f"[조회 결과] 같은 요리 후보 {len(candidates)}개")
            print("[제외 조건]", ", ".join(exclusions) if exclusions else "없음")
            recipes = []
            selected_numbers = []
            for number, recipe in enumerate(candidates, start=1):
                blocked = excluded_ingredients(recipe, exclusions)
                if blocked:
                    print(f"[후보 {number}] 제외: {', '.join(blocked)} 포함")
                else:
                    print(f"[후보 {number}] 통과: {recipe['recipe_id']} {recipe['recipe_name']}")
                    recipes.append(recipe)
                    selected_numbers.append(number)
            print(f"[필터 결과] {len(candidates)}개 → {len(recipes)}개")
            if not recipes:
                current_recipe_name = name
                current_exclusions = exclusions
                history.clear()
                print("답변: 해당 재료 제외 조건에 맞는 레시피가 저장되어 있지 않습니다.")
                print("[RAG 근거] 0개 — 답변 생성 LLM을 호출하지 않았습니다.")
                continue
            print("[3. RAG 근거] 통과한 레코드를 답변 근거로 사용합니다.")
            print(json.dumps(recipes, ensure_ascii=False, indent=2))
            messages = build_rag_messages(question, recipes, history, exclusions)
            if analysis["response_type"] == "steps":
                print("[4. 단계 출력] 저장된 steps 순서에 번호를 붙입니다.")
                answer, _ = format_step_answer([
                    {"candidate": number, "data": recipe}
                    for number, recipe in zip(selected_numbers, recipes)
                ])
            else:
                print("[4. 답변 생성] 검색된 레시피를 포함해 외부 답변 API 호출 중...")
                answer = chat_completion(messages)
            print("\n답변:", answer)
            # 실제 검색 결과를 Python이 표시합니다. 모델의 출처 생성에 의존하지 않습니다.
            print("[사용한 근거]", ", ".join(f"{r['recipe_id']} {r['source']['url']}" for r in recipes))
            current_recipe_name = name
            current_exclusions = exclusions
            history.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer},
            ])
            history = history[-4:]
        except (ValueError, AnswerAPIError, RecipeStoreError) as error:
            print(error)
            continue

        except (KeyError, TypeError) as error:
            print("레시피 데이터 형식을 확인해 주세요:", error)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n챗봇을 종료합니다.")
