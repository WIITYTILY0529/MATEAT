import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


DATA_PATH = Path(__file__).resolve().parent / "data" / "recipes.json"
DB_PATH = DATA_PATH.with_suffix(".sqlite3")

SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY,
    recipe_name TEXT NOT NULL CHECK (length(trim(recipe_name)) > 0),
    name_key TEXT NOT NULL,
    cooking_time INTEGER NOT NULL CHECK (typeof(cooking_time) = 'integer' AND cooking_time > 0),
    servings INTEGER NOT NULL CHECK (typeof(servings) = 'integer' AND servings > 0),
    metadata TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS recipes_name_key_idx ON recipes (name_key);
CREATE TABLE IF NOT EXISTS ingredients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0)
);
CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_id INTEGER NOT NULL REFERENCES recipes (id),
    position INTEGER NOT NULL CHECK (position > 0),
    ingredient_id INTEGER NOT NULL REFERENCES ingredients (id),
    PRIMARY KEY (recipe_id, position),
    UNIQUE (recipe_id, ingredient_id)
);
CREATE TABLE IF NOT EXISTS recipe_steps (
    recipe_id INTEGER NOT NULL REFERENCES recipes (id),
    position INTEGER NOT NULL CHECK (position > 0),
    instruction TEXT NOT NULL CHECK (length(trim(instruction)) > 0),
    PRIMARY KEY (recipe_id, position)
);
"""


def normalize(value: str) -> str:
    return "".join(value.split()).casefold()


def seed_recipes(db: sqlite3.Connection) -> None:
    records = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    for record in records:
        name = record["recipe_name"]
        ingredients, steps = record["ingredients"], record["steps"]
        if any(
            not isinstance(items, list) or not items
            or any(not isinstance(item, str) or not item.strip() for item in items)
            for items in (ingredients, steps)
        ):
            raise ValueError(f"{name}의 재료 또는 조리 단계 데이터가 올바르지 않습니다.")
        metadata = {key: value for key, value in record.items() if key not in {
            "recipe_name", "ingredients", "steps", "cooking_time", "servings"
        }}
        recipe_id = db.execute(
            "INSERT INTO recipes (recipe_name, name_key, cooking_time, servings, metadata)"
            " VALUES (?, ?, ?, ?, ?)",
            (name, normalize(name), record["cooking_time"], record["servings"],
             json.dumps(metadata, ensure_ascii=False)),
        ).lastrowid
        for position, ingredient in enumerate(ingredients, 1):
            db.execute("INSERT INTO ingredients (name) VALUES (?) ON CONFLICT (name) DO NOTHING",
                       (ingredient,))
            db.execute(
                "INSERT INTO recipe_ingredients SELECT ?, ?, id FROM ingredients WHERE name = ?",
                (recipe_id, position, ingredient),
            )
        db.executemany(
            "INSERT INTO recipe_steps (recipe_id, position, instruction) VALUES (?, ?, ?)",
            ((recipe_id, position, step) for position, step in enumerate(steps, 1)),
        )


@contextmanager
def open_store():
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            db.executescript(SCHEMA)
            # 다른 연결이 초기 데이터 적재를 마쳤을 수 있습니다.
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                seed_recipes(db)
                db.execute("PRAGMA user_version = 1")
        elif version != 1:
            raise ValueError(f"지원하지 않는 레시피 DB 버전입니다: {version}")
        else:
            db.execute("BEGIN")
        yield db


def load_recipes() -> list[dict]:
    return read_recipes()


def find_recipes(recipe_name: str) -> list[dict]:
    """같은 이름의 모든 레시피를 반환합니다."""
    return read_recipes(normalize(recipe_name))


def read_recipes(name_key: str | None = None) -> list[dict]:
    # 고정 SQL 조건만 조합하고 요리명은 파라미터로 전달합니다.
    where = "" if name_key is None else " WHERE r.name_key = ?"
    params = () if name_key is None else (name_key,)
    with open_store() as db:
        recipes = {
            recipe_id: {
                "recipe_name": name, "ingredients": [], "steps": [],
                "cooking_time": minutes, "servings": servings, **json.loads(metadata),
            }
            for recipe_id, name, minutes, servings, metadata in db.execute(
                "SELECT r.id, r.recipe_name, r.cooking_time, r.servings, r.metadata FROM recipes r"
                + where + " ORDER BY r.id", params,
            )
        }
        for recipe_id, ingredient in db.execute(
            "SELECT r.id, i.name FROM recipes r JOIN recipe_ingredients ri ON ri.recipe_id = r.id"
            " JOIN ingredients i ON i.id = ri.ingredient_id" + where + " ORDER BY r.id, ri.position",
            params,
        ):
            recipes[recipe_id]["ingredients"].append(ingredient)
        for recipe_id, step in db.execute(
            "SELECT r.id, s.instruction FROM recipes r JOIN recipe_steps s ON s.recipe_id = r.id"
            + where + " ORDER BY r.id, s.position", params,
        ):
            recipes[recipe_id]["steps"].append(step)
    return list(recipes.values())


def recipe_vocabulary() -> tuple[list[str], list[str]]:
    with open_store() as db:
        names = [name for (name,) in db.execute(
            "SELECT recipe_name FROM recipes GROUP BY recipe_name ORDER BY MIN(id)"
        )]
        ingredients = [name for (name,) in db.execute("SELECT name FROM ingredients ORDER BY name")]
    return names, ingredients


def recipe_count() -> int:
    with open_store() as db:
        return db.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]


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
