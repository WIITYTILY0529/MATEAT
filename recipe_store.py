import json
from pathlib import Path


DATA_PATH = Path(__file__).resolve().parent / "data" / "recipes.json"


def load_recipes() -> list[dict]:
    """JSON 파일을 읽어 레시피 목록을 반환합니다."""
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def normalize(value: str) -> str:
    return "".join(value.split()).casefold()


def find_recipes(recipe_name: str) -> list[dict]:
    """같은 이름의 모든 레시피를 반환합니다."""
    return [r for r in load_recipes() if normalize(r["recipe_name"]) == normalize(recipe_name)]


def excluded_ingredients(recipe: dict, exclusions: list[str]) -> list[str]:
    """재료 목록에서 제외 조건과 일치하는 재료를 찾습니다."""
    ingredients = {normalize(item) for item in recipe["ingredients"]}
    return [item for item in exclusions if normalize(item) in ingredients]


def find_recipe(recipe_name: str) -> dict | None:
    """기존 단일 레시피 조회용 함수. 챗봇은 find_recipes를 사용합니다."""
    matches = find_recipes(recipe_name)
    return matches[0] if matches else None


if __name__ == "__main__":
    name = input("찾을 요리 이름: ").strip()
    result = find_recipe(name)
    if result is None:
        print("저장된 레시피를 찾지 못했습니다.")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
