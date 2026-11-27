"""Conservative arithmetic preview. Never infers density, cup size or cooking time."""
from decimal import Decimal, localcontext
from .models import DomainError, RecipeDetail
from .boundaries import PantryItem, UserContext

UNITS={"kg":("mass",Decimal(1000)),"g":("mass",Decimal(1)),"mg":("mass",Decimal("0.001")),
       "l":("volume",Decimal(1000)),"ml":("volume",Decimal(1)),"리터":("volume",Decimal(1000)),"밀리리터":("volume",Decimal(1))}
COUNTS={"개","장","대","알","마리"}


def load_pantry(repository, user_id):
    try:
        context = UserContext.model_validate(repository.get_user_context(user_id))
    except ValueError:
        raise DomainError("재고 데이터 형식을 확인해 주세요.") from None
    if context.id != user_id:
        raise DomainError("재고 조회 결과의 소유자가 일치하지 않습니다.")
    return context.pantry


def convert(value,source,target):
    number=Decimal(str(value))
    if not number.is_finite() or number<0:raise ValueError("Quantity must be finite and nonnegative")
    source=source.strip();target=target.strip()
    if source==target:return number
    a=UNITS.get(source.casefold());b=UNITS.get(target.casefold())
    if a is None or b is None or a[0]!=b[0]:return None
    return number*a[1]/b[1]


def display(value):
    with localcontext() as context:
        context.prec=max(40,len(value.as_tuple().digits)+max(0,value.adjusted())+10)
        return format(value.quantize(Decimal("0.000001")).normalize(),"f")


def plan_quantities(recipe: dict,pantry: list[dict] | None,*,servings: int) -> dict:
    RecipeDetail.model_validate(recipe)
    if recipe.get('servings') is None or any(i.get('quantity') is None or not i.get('unit') for i in recipe['ingredients']):
        raise ValueError('기준 인분·재료 수량·단위가 미상인 레시피는 계산할 수 없습니다.')
    if type(servings) is not int or not 1<=servings<=100:raise ValueError("Servings must be 1..100")
    supplied=[PantryItem.model_validate(i) for i in pantry] if pantry is not None else None
    original_servings = Decimal(recipe["servings"])
    rows=[]
    for ingredient in recipe["ingredients"]:
        demand = Decimal(str(ingredient["quantity"])) * servings / original_servings
        row={"ingredient_id":ingredient["ingredient_id"],"name":ingredient["name"],"required":ingredient["required"],
             "required_quantity":display(demand),"unit":ingredient["unit"],"available_quantity":None,"shortage":None,
             "status":"not_checked","fractional_count":ingredient["unit"] in COUNTS and demand!=demand.to_integral_value()}
        if supplied is not None:
            amounts=[convert(i.quantity,i.unit,ingredient["unit"]) for i in supplied if i.ingredient_id==ingredient["ingredient_id"]]
            known=sum((x for x in amounts if x is not None),Decimal(0))
            if any(x is None for x in amounts) and known<demand:
                row["status"]="not_comparable"
            else:
                row.update(status="sufficient" if known>=demand else "insufficient",available_quantity=display(known),shortage=display(max(Decimal(0),demand-known)))
        rows.append(row)
    return {"recipe_id":recipe["id"],"original_servings":recipe["servings"],"preview_servings":servings,"items":rows,
            "recipe_changed":False,"inventory_changed":False,"cooking_steps_scaled":False,"safety_verified":False,
            "basis":"arithmetic_on_supplied_values","notes":["원본 레시피·조리 시간·단계는 바꾸지 않았습니다.","표시는 소수점 6자리로 반올림합니다.","밀도·컵/스푼 용량·재료 1개의 무게는 추정하지 않습니다.","개수의 소수 결과는 계산값이며 손질·조리 지침이 아닙니다."]}
