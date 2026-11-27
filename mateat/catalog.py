"""Optional local reviewed catalog, using the same recipe/profile DTO boundary."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .models import RecipeDetail
from .quality import SourceGate, SourceReview, normalize
from .repository import DEFAULT_SEED, DocumentRepository


class CatalogEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipe: RecipeDetail
    source_review: SourceReview


class CatalogDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    entries: list[CatalogEntry] = Field(max_length=500)


class ReviewedCatalogRepository(DocumentRepository):
    """User/profile data remains synthetic. External recipe snapshots are gated."""

    def __init__(self, catalog_path: Path | None, *, mode: str = "demo", seed_path: Path = DEFAULT_SEED, gate: SourceGate | None = None, context_document: dict | None = None):
        synthetic_context = context_document is None
        document = json.loads(Path(seed_path).read_text(encoding="utf-8")) if synthetic_context else context_document
        super().__init__(document)
        self.user_data_kind = "synthetic_demo" if synthetic_context else "provided_context"
        if not synthetic_context:
            self._recipes = {}
        if mode not in {"demo", "reviewed"}:
            raise ValueError("Unknown catalog mode")
        self.mode = mode
        self.data_origin = "synthetic_demo" if mode == "demo" and catalog_path is None else "mixed_catalog_synthetic_user" if mode == "demo" else "reviewed_catalog_synthetic_user"
        if not synthetic_context:self.data_origin = "reviewed_catalog_provided_context" if mode=="reviewed" else "provided_context"
        self.catalog_report = []
        if mode == "reviewed":
            self._recipes = {}
        if catalog_path is None:
            return
        source = Path(catalog_path)
        if source.stat().st_size > 8_000_000:
            raise ValueError("Catalog file exceeds 8 MB")
        document = CatalogDocument.model_validate_json(source.read_text(encoding="utf-8"))
        gate = gate or SourceGate()
        seen_ids = set(self._recipes)
        seen_content = set()
        seen_origins = set()
        for entry in document.entries:
            recipe = entry.recipe.model_dump(mode="json")
            recipe["source_review"] = entry.source_review.model_dump(mode="json")
            clean, assessment = gate.prepare(recipe)
            result = {"recipe_id": recipe["id"], **assessment.model_dump(mode="json", exclude={"evidence"})}
            if assessment.status != "accept":
                self.catalog_report.append(result)
                continue
            origin = entry.source_review.origin_group_id
            if origin and origin in seen_origins:
                result.update(status="exclude",reasons=["duplicate_origin_group"])
            elif recipe["id"] in seen_ids:
                result.update(status="exclude", reasons=["duplicate_recipe_id"])
            elif any(item["ingredient_id"] not in self._ingredients for item in recipe["ingredients"]):
                result.update(status="hold", reasons=["ingredient_id_not_in_current_catalog"])
            elif not set(recipe["tool_ids"]) <= self._tools.keys():
                result.update(status="hold", reasons=["tool_id_not_in_current_catalog"])
            else:
                content = normalize(recipe["title"]) + json.dumps(
                    [[i["ingredient_id"], i["quantity"], i["unit"]] for i in recipe["ingredients"]], sort_keys=True,
                ) + "".join(normalize(s["instruction"]) for s in recipe["steps"])
                signature = hashlib.sha256(content.encode()).hexdigest()
                if signature in seen_content:
                    result.update(status="exclude", reasons=["duplicate_recipe_content"])
                elif assessment.status == "accept":
                    # Raw review is kept on the private repository side and is stripped
                    # before the recipe is sent to the model or client.
                    self._recipes[recipe["id"]] = deepcopy(recipe)
                    seen_ids.add(recipe["id"])
                    seen_content.add(signature)
                    if origin:seen_origins.add(origin)
            self.catalog_report.append(result)

    def get_recipe_catalog(self):
        return super().get_recipe_catalog()

    def list_saved_recipes(self, user_id: str):
        return super().list_saved_recipes(user_id) if self.mode == "demo" else []
