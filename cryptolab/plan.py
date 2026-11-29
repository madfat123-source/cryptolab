"""Cost-adjusted hypothetical position sizing for research plans."""

from math import isfinite


def calculate_plan(
    side: str, entry: float, stop: float, target: float, capital: float,
    risk_pct: float, fee_bps: float,
) -> dict:
    values = (entry, stop, target, capital, risk_pct, fee_bps)
    if not all(isfinite(value) for value in values):
        raise ValueError("Введите конечные числовые значения.")
    if min(entry, stop, target, capital, risk_pct) <= 0 or risk_pct > 100 or fee_bps < 0:
        raise ValueError("Цены, капитал и риск должны быть положительными. Риск — до 100%, комиссии — от 0.")
    if side not in {"Long", "Short"}:
        raise ValueError("Выберите Long или Short.")
    if side == "Long" and not stop < entry < target:
        raise ValueError("Для Long цены должны идти в порядке Stop < Entry < Target.")
    if side == "Short" and not target < entry < stop:
        raise ValueError("Для Short цены должны идти в порядке Target < Entry < Stop.")

    fee = fee_bps / 20_000
    entry_fee = fee * entry
    loss_per_unit = abs(entry - stop) + entry_fee + fee * stop
    reward_per_unit = abs(target - entry) - entry_fee - fee * target
    if reward_per_unit <= 0:
        raise ValueError("Потенциальное вознаграждение должно превышать комиссии.")
    loss = capital * (risk_pct / 100)
    quantity = loss / loss_per_unit
    notional = entry * quantity
    profit = quantity * reward_per_unit
    reward_risk = reward_per_unit / loss_per_unit
    if not all(isfinite(value) for value in (loss_per_unit, quantity, notional, profit, reward_risk)):
        raise ValueError("Размеры цен или капитала выходят за диапазон расчёта.")
    if side == "Long" and notional * (1 + fee) > capital:
        raise ValueError("Spot Long превышает доступный капитал с комиссией входа. Уменьшите риск.")
    return {
        "quantity": quantity, "notional": notional, "loss": loss,
        "profit": profit, "reward_risk": reward_risk,
    }
