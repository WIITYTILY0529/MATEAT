"""Prepare a bounded batch of English title rows for the team DB operator."""
import argparse
import json
from pathlib import Path

from .recipe_store import list_recipe_titles, query_all
from .translate import HANGUL, MAX_TEXTS, _translate_chunk


def prepare(limit):
    saved = query_all("recipe_english_titles", "recipe_id,source_title,english_title", "recipe_id")
    known = {row["source_title"]: row["english_title"] for row in saved}
    existing = {(row["recipe_id"], row["source_title"]) for row in saved}
    candidates = [row for row in list_recipe_titles()
                  if (row["recipe_id"], row["recipe_name"]) not in existing][:limit]
    missing = list(dict.fromkeys(
        row["recipe_name"] for row in candidates if HANGUL.search(row["recipe_name"]) and row["recipe_name"] not in known
    ))
    for start in range(0, len(missing), MAX_TEXTS):
        known.update(_translate_chunk(missing[start:start + MAX_TEXTS]))
    results = []
    for row in candidates:
        source = row["recipe_name"]
        title = known.get(source) if HANGUL.search(source) else source
        if title and len(title) <= 400:
            results.append({"recipe_id": row["recipe_id"], "source_title": source, "english_title": title})
    return len(candidates), results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.limit <= 200:
        parser.error("--limit must be between 1 and 200")
    count, rows = prepare(args.limit)
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prepared {len(rows)} of {count} titles")


if __name__ == "__main__":
    main()
