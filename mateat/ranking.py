"""Explainable, opt-in weighted ordering after hard filters and source gating."""

from copy import deepcopy
from datetime import datetime, timezone

from .policy import RankingPolicy
from .quality import Assessment


class Ranker:
    def __init__(self, policy: RankingPolicy | None = None, *, now=None):
        self.policy = policy or RankingPolicy.load()
        self.now = now or (lambda: datetime.now(timezone.utc))

    def score(self, recipe: dict, profile: dict, assessment: Assessment, *, use_fridge: bool, prefer_quick: bool = False) -> dict:
        if assessment.status not in {"accept", "development_only"}:
            raise ValueError("Only gated candidates may be scored")
        values = {}
        inactive = {}
        explanations = {}
        if use_fridge:
            required = [i for i in recipe["ingredients"] if i["required"]]
            known = all(i.get("inventory_status") in {"in_fridge", "missing"} for i in required)
            if required and known:
                values["ingredient_presence"] = sum(i["inventory_status"] == "in_fridge" for i in required) / len(required)
                explanations["ingredient_presence"] = "필수 재료 종류 보유 비율이며 수량 충족 검사는 아님"
            else:
                inactive["ingredient_presence"] = "재료 보유 상태 미확인"
        else:
            inactive["ingredient_presence"] = "냉장고 OFF: 0점 대신 가중치에서 제외"
        if profile.get("skill_level") and recipe.get("difficulty"):
            values["skill_fit"] = 0.5
            explanations["skill_fit"] = "난이도 라벨은 있으나 단계 부담의 상세 적합성은 미검증"
        else:
            inactive["skill_fit"] = "숙련도 정보 없음"
        preferences = set(profile.get("preferences", [])) | set(profile.get("favorite_foods", []))
        if preferences:
            values["explicit_preferences"] = len(preferences & set(recipe.get("tags", []))) / len(preferences)
            explanations["explicit_preferences"] = "명시적 선호 태그 일치 비율이며 영양 효능 검증은 아님"
        else:
            inactive["explicit_preferences"] = "명시적 취향 없음"
        if prefer_quick:
            minutes = recipe["estimated_minutes"]
            values["time_preference"] = 1.0 if minutes <= 10 else 0.7 if minutes <= 20 else 0.4 if minutes <= 30 else 0.1
            explanations["time_preference"] = "빠른 조리 선호에만 적용하는 초기 시간 구간 점수"
        else:
            inactive["time_preference"] = "빠른 조리 선호를 명시하지 않음"
        # No verified season/trend data is available in the current adapter.
        inactive["season"] = "검토된 지역·계절 자료 없음"
        inactive["organic_trend"] = "검토된 비유료 트렌드 자료 없음"
        if assessment.status == "accept":
            for signal in assessment.ranking_signals:
                if not signal.valid_from <= self.now() <= signal.valid_until:
                    continue
                if signal.kind == "skill_fit":
                    applicable = signal.skill_level == profile.get("skill_level")
                else:
                    applicable = signal.region == profile.get("region")
                if applicable:
                    values[signal.kind] = signal.score
                    inactive.pop(signal.kind, None)
                    explanations[signal.kind] = "승인된 검토 기록의 대상·기간 일치 신호"
        total = sum(self.policy.personalization_weights[k] for k in values)
        weights = {k: self.policy.personalization_weights[k] / total for k in values} if total else {}
        p = sum(weights[k] * values[k] for k in weights) if weights else None
        q = assessment.quality_score if assessment.status == "accept" else None
        combined = 100 * (self.policy.combined_weights["quality"] * q + self.policy.combined_weights["personalization"] * p) if q is not None and p is not None else None
        return {
            "policy_version": self.policy.version, "calibrated": self.policy.calibrated,
            "quality_status": assessment.status, "quality_score": q,
            "personalization_score": round(p, 6) if p is not None else None,
            "combined_score": round(combined, 6) if combined is not None else None,
            "basis": "combined" if combined is not None else "quality_only" if q is not None else "development_personalization_only",
            "active_components": values, "normalized_weights": weights,
            "inactive_components": inactive, "explanations": explanations,
            "scores_are_probabilities": False,
        }

    @staticmethod
    def order(candidates: list[dict]) -> list[dict]:
        def key(row):
            score = row["ranking"]
            # Reviewed candidates and development fixtures are separate evidence groups.
            if score["quality_status"] == "accept":
                return (0, -(score["combined_score"] if score["combined_score"] is not None else 100 * score["quality_score"]), row["recipe_id"])
            return (1, -(score["personalization_score"] or 0), row["estimated_minutes"], row["recipe_id"])
        return sorted(deepcopy(candidates), key=key)
