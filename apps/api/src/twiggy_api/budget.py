"""What a user can do about a cart that is over budget: continue, swap a dish, or leave one out."""
from __future__ import annotations

import re
from collections.abc import Callable

from .models import Dish
from .schemas import BudgetLeaveOut, BudgetSwap, BudgetWarning, CartLine

MAX_SWAPS = 2
MAX_LEAVE_OUT = 3
_SIZE = re.compile(r"\s*\(.*\)$")
_GENERIC = {"veg", "masala", "curry", "fried", "special", "combo"}  # say nothing about what the dish is


def _base(name: str) -> str:
    return _SIZE.sub("", name).lower()


def similarity(a: Dish, b: Dish) -> int:
    """0 when the dishes have nothing in common; the same dish in another size scores highest."""
    if _base(a.name) == _base(b.name):
        return 10
    shared = (set(_base(a.name).split()) & set(_base(b.name).split())) - _GENERIC
    if not shared:
        return 0
    return 2 * len(shared) + (a.veg_type == b.veg_type) + (abs(a.spice_level - b.spice_level) <= 1)


def warning(lines: list[tuple[CartLine, Dish]], menu: list[Dish], total: int, budget: int,
            allowed: Callable[[CartLine, Dish], bool]) -> BudgetWarning:
    """`allowed` applies the rules of whoever eats the line, so a swap is never an unsafe suggestion."""
    swaps: list[BudgetSwap] = []
    leave_out: list[BudgetLeaveOut] = []
    in_cart = {dish.id for _, dish in lines}
    for line, dish in sorted(lines, key=lambda pair: -pair[0].line_total):
        rest = total - line.line_total
        leave_out.append(BudgetLeaveOut(dish_id=dish.id, name=dish.name, for_person=line.for_person, new_total=rest))
        options = [d for d in menu if d.id not in in_cart and rest + d.price * line.quantity <= budget
                   and similarity(dish, d) and allowed(line, d)]
        if options:
            best = max(options, key=lambda d: (similarity(dish, d), d.rating, d.price))
            swaps.append(BudgetSwap(dish_id=dish.id, name=dish.name, for_person=line.for_person, new_dish_id=best.id,
                                    new_name=best.name, new_price=best.price,
                                    new_total=rest + best.price * line.quantity))
    return BudgetWarning(
        message=f"The total of ₹{total} is ₹{total - budget} over the user's budget of ₹{budget}. Tell them and let "
                "them choose: continue anyway, swap a dish for a similar cheaper one, or leave a dish out.",
        over_by=total - budget, swaps=swaps[:MAX_SWAPS], leave_out=leave_out[:MAX_LEAVE_OUT])
