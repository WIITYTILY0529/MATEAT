"""레시피 제출 페이지(share/recipe_submit.html)를 최신 Supabase 기준 데이터로 다시 만듭니다.

    python share/build_submit_page.py

SUPABASE_URL, SUPABASE_KEY가 필요합니다. 만든 파일은 Claude Artifact로 다시 게시합니다.
"""
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from extract_recipe import EXAMPLE, FIELDS, known_ingredients, registered_posts  # noqa: E402

seed = (ROOT / "supabase" / "mateat_mock_db.sql").read_text(encoding="utf-8")
schema = seed[seed.index("CREATE SCHEMA"):seed.index("WITH seed")].strip()  # 7개 테이블 정의

data = {
    "schema": schema,
    "example": EXAMPLE,
    "fields": FIELDS,
    "ingredients": known_ingredients(),
    "posts": registered_posts(),
    "snapshot_date": datetime.date.today().isoformat(),
}
embed = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
template = (ROOT / "share" / "recipe_submit.template.html").read_text(encoding="utf-8")
out = ROOT / "share" / "recipe_submit.html"
out.write_text(template.replace("__EMBED__", embed), encoding="utf-8")
print(f"{out} (재료 {len(data['ingredients'])}개, 등록된 글 {len(data['posts'])}개)")
