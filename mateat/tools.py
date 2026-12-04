"""LLM에 노출하는 도구 스키마와 인자 검증."""
import json
import logging

log = logging.getLogger("mateat")


def tool_schema(name, description, properties, *, optional_fields=()):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": [key for key in properties if key not in optional_fields],
                "additionalProperties": False,
            },
        },
    }


TEXT = {"type": "string"}


NAMES = {"type": "array", "items": TEXT}


SEARCH_FIELDS = {
    "include_ingredients": {**NAMES, "description":
        "반드시 들어가야 하는 재료. 사용자가 '꼭 넣어', '~로 만들'처럼 요청한 재료만 넣는다."},
    "exclude_ingredients": {**NAMES, "description":
        "들어가면 안 되는 재료. '~없이', '~빼고', '~말고', '~안 들어가는', '~없는'이 붙은 재료를 넣는다."},
    "dish_name": {"type": ["string", "null"], "description":
        "'김치찌개', '타르트'처럼 사용자가 말한 메뉴 이름만 넣는다. 특정 메뉴가 없는 일반 추천이면 null. "
        "재료 조건이나 '요리', '메뉴' 같은 일반어, 요청 문장을 넣지 않는다. "
        "'밥', '국', '국물', '찌개', '반찬', '디저트' 같은 분류어는 넣어도 된다."},
    "max_minutes": {"type": ["integer", "null"], "description":
        "'15분 안에', '10분 만에'처럼 조리 시간 상한을 말하면 그 분 수. 없으면 null. "
        "결과의 time_known이 false인 레시피는 원문에 시간이 없어 '조리 시간 미확인'으로 안내한다."},
    "cooking_tools": {**NAMES, "description":
        "'전자레인지만', '프라이팬 하나로'처럼 쓸 수 있는 가열 도구를 제한하면 그 도구 이름들. 없으면 빈 배열."},
}


SEARCH_DEFAULTS = {"include_ingredients": [], "exclude_ingredients": [], "dish_name": None,
                   "max_minutes": None, "cooking_tools": []}


SEARCH_TOOL = tool_schema(
    "search_recipes",
    "메뉴 이름과 포함·제외 재료로 레시피를 검색한다. 지정하지 않은 조건은 생략한다. 예시: "
    "'김치찌개 레시피 찾아줘' → {\"dish_name\": \"김치찌개\"}; "
    "'돼지고기가 안 들어가는 요리 추천해줘' → {\"exclude_ingredients\": [\"돼지고기\"]}; "
    "'김치 넣은 찌개' → {\"dish_name\": \"찌개\", \"include_ingredients\": [\"김치\"]}; "
    "'두부 들어간 국' → {\"dish_name\": \"국\", \"include_ingredients\": [\"두부\"]}; "
    "'15분 안에 먹을 밥 요리' → {\"dish_name\": \"밥\", \"max_minutes\": 15}; "
    "'프라이팬 하나로' → {\"cooking_tools\": [\"프라이팬\"]}",
    SEARCH_FIELDS, optional_fields=SEARCH_FIELDS,
)


FRIDGE_TOOLS = [
    tool_schema("list_fridge_items",
                "냉장고 전체 재고 목록을 조회한다. '냉장고에 뭐 있어?'처럼 재고 자체를 물을 때만 사용한다. "
                "특정 레시피에 무엇이 부족한지는 이 도구가 아니라 compare_recipe_to_fridge로 확인한다.", {}),
    tool_schema(
        "find_recipes_by_fridge",
        "냉장고 재고로 만들 수 있는 정도(충족도) 순으로 레시피를 찾는다. "
        "조건이 없으면 빈 객체 {}로 호출한다. 사용자가 뺀 재료는 exclude_ingredients에 넣는다. "
        "예: '냉장고 재료로 돼지고기 없이' → {\"exclude_ingredients\": [\"돼지고기\"]}",
        SEARCH_FIELDS, optional_fields=SEARCH_FIELDS,
    ),
    tool_schema(
        "propose_fridge_changes",
        "사용자가 냉장고 재고에 재료를 등록·삭제하거나 수량을 바꿔 달라고 할 때 변경안을 미리 보여 준다. "
        "한 번의 요청에 포함된 변경을 모두 한 호출에 넣는다. 레시피에서 재료를 빼거나 바꾸는 요청에는 쓰지 않는다. "
        "추가할 수량이나 단위를 모르면 먼저 물어본다. 사용자가 이미 확인한다고 말해도 도구는 미리보기만 만든다.",
        {"changes": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["action", "name", "amount", "unit"],
            "properties": {
                "action": {"type": "string", "enum": ["add", "update", "delete"], "description":
                           "add는 지정량을 더함, update는 보유량을 지정량으로 설정, delete는 해당 항목 전체를 삭제."},
                "name": {**TEXT, "description": "냉장고 재료 이름."},
                "amount": {"type": ["number", "null"], "description": "추가량 또는 수정 후 수량. 전체 삭제면 null."},
                "unit": {"type": ["string", "null"], "description": "kg, g, ml, L, 개 중 하나. 삭제하거나 기존 단위를 유지하면 null."},
            },
        }}},
    ),
]


DETAIL_TOOL = tool_schema(
    "get_recipe_details",
    "레시피 하나의 재료·분량, 조리 도구, 단계, 조리 시간, 출처를 조회한다. 레시피끼리 도구·단계·시간을 비교하거나 "
    "조리 중이 아닌 레시피의 내용을 물을 때 사용한다. recipe_id는 검색 결과의 값을 쓴다.",
    {"recipe_id": TEXT},
)


RECIPE_TOOLS = {
    "compare_recipe_to_fridge": ("레시피 필요량을 냉장고 보유량과 비교해 없거나 부족한 재료를 알려 준다. "
                                 "'뭐가 부족해?', '더 사야 할 거 있어?', '부족한 재료 알려줘'처럼 냉장고와 비교하는 질문에 사용한다. "
                                 "'새우젓 얼마나 넣어?'처럼 레시피에 적힌 분량만 묻는 질문에는 쓰지 않는다. "
                                 "조리 중이면 분량은 시스템 메시지의 레시피 자료로 답한다.", {}),
    "lookup_substitution": ("'A 대신 뭐 써?', 'A 없는데 어떡해?'처럼 재료를 바꾸거나 빼는 질문에 사용한다. 선택한 원문의 보유 대체재를 먼저 찾는다. 냉장고 사용이 켜져 있고 보유한 원문 후보가 없으면 조리 용도에 맞는 냉장고 후보를 찾는다. 다른 레시피는 별개의 대안이다. exclude_ingredients에는 대화에서 빼 달라고 한 다른 재료를 넣는다.", {"ingredient": TEXT, "exclude_ingredients": NAMES}),
}


def read_tool_args(call, schemas, selected_id=None):
    name = call["function"]["name"]
    if name not in schemas:
        raise ValueError(f"사용할 수 없는 도구입니다 ({name}).")
    raw = (call["function"].get("arguments") or "").strip()
    args = json.loads(raw or "{}")
    if selected_id and name in RECIPE_TOOLS and isinstance(args, dict):
        # 조리 중에는 사용자가 선택한 레시피 ID를 앱에서 연결합니다.
        if "recipe_id" in args:
            log.warning("인자 보정 %s: 모델이 넘긴 recipe_id=%r 를 선택 레시피 %s로 대체", name, args["recipe_id"], selected_id)
            args.pop("recipe_id")
    if name == "compare_recipe_to_fridge" and isinstance(args, dict):
        # 전체 재료를 비교하므로 모델이 넘긴 재료도 결과에 포함됩니다.
        if isinstance(args.get("ingredient"), str):
            log.warning("인자 보정 %s: 지원하지 않는 ingredient=%r 제거 (전체 재료 비교)", name, args["ingredient"])
            args.pop("ingredient")
    defaults = {"lookup_substitution": {"exclude_ingredients": []},
                "search_recipes": dict(SEARCH_DEFAULTS),
                "find_recipes_by_fridge": dict(SEARCH_DEFAULTS)}
    if isinstance(args, dict):
        filled = [key for key in defaults.get(name, {}) if key not in args]
        for key in filled:
            args[key] = defaults[name][key]
        if filled:
            log.debug("생략 인자 기본값 적용 %s: %s", name, filled)
    return validate_tool_args(name, args, schemas[name])


def validate_tool_args(name, args, fields):
    if not isinstance(args, dict) or args.keys() != fields.keys():
        raise ValueError(f"{name} 인자 불일치 · 예상 {list(fields)}, 수신 {list(args) if isinstance(args, dict) else type(args).__name__}")
    for key, value in args.items():
        field = fields[key]
        kind = field.get("type")
        kinds = kind if isinstance(kind, list) else [kind]
        if kind == "array":
            item_fields = field["items"].get("properties")
            valid = isinstance(value, list) and len(value) >= field.get("minItems", 0)
            if valid and item_fields is not None:
                for item in value:
                    validate_tool_args(name, item, item_fields)
            elif valid:
                valid = all(isinstance(item, str) and item.strip() for item in value)
        elif value is None:
            valid = "null" in kinds
        elif "integer" in kinds:
            valid = type(value) is int and value > 0
        elif "number" in kinds:
            valid = type(value) in (int, float) and value > 0
        else:
            valid = isinstance(value, str) and bool(value.strip())
        if valid and "enum" in field:
            valid = value in field["enum"]
        if not valid:
            raise ValueError(f"도구 인자 형식이 올바르지 않습니다 ({key}).")
    return args



def tool_error(messages, results, call, error, args=None):
    if args is None:
        try:
            args = json.loads(call["function"].get("arguments") or "{}")
        except (ValueError, TypeError):
            args = {"raw": call["function"].get("arguments")}
    detail = f"{type(error).__name__}: {error}"
    results.append((call["function"]["name"], args, {"error": detail}))
    messages.append({
        "role": "tool", "tool_call_id": call["id"],
        "content": json.dumps({"error": detail, "hint": "인자를 도구 스키마에 맞게 고쳐 다시 호출하세요."},
                              ensure_ascii=False),
    })
