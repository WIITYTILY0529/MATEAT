"""레시피 제출 페이지(share/recipe_submit.html)를 최신 Supabase 기준 데이터로 다시 만듭니다.

    python share/build_submit_page.py

    python share/build_submit_page.py --site https://<worker 주소>

SUPABASE_URL, SUPABASE_KEY가 필요합니다. 'Claude로 추출' 버튼이 열 주소는 MATEAT_CLAUDE_PAGE로 줍니다. 기본은 Claude Artifact용 share/recipe_submit.html이고,
--site를 주면 GitHub Pages용 recipe-submit-site/index.html(Worker로 링크 가져오기·추출)을 만듭니다.
"""
import datetime
import json
import os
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
    "worker": sys.argv[2].rstrip("/") if sys.argv[1:2] == ["--site"] and len(sys.argv) > 2 else "",
}
embed = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
template = (ROOT / "share" / "recipe_submit.template.html").read_text(encoding="utf-8")
page = template.replace("__EMBED__", embed).replace("__CLAUDE_PAGE__", os.environ.get("MATEAT_CLAUDE_PAGE", ""))
if data["worker"]:  # Pages는 문서 골격을 직접 씁니다.
    out = ROOT / "recipe-submit-site" / "index.html"
    page = ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"></head><body>' + page + "</body></html>")
else:
    out = ROOT / "share" / "recipe_submit.html"
out.write_text(page, encoding="utf-8")
print(f"{out} (재료 {len(data['ingredients'])}개, 등록된 글 {len(data['posts'])}개)")
