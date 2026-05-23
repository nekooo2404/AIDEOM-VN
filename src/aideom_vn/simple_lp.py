"""Exercise 2: simple four-item digital budget linear program."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pulp
from scipy.optimize import linprog


ITEMS_B2 = ["I", "D", "H", "R&D"]
ITEM_LABELS_B2 = {
    "I": "Hạ tầng số",
    "D": "Chuyển đổi số DN",
    "H": "Nhân lực số",
    "R&D": "R&D / AI chiến lược",
}
OBJECTIVE_COEFFICIENTS = np.array([0.85, 1.20, 0.95, 1.35], dtype=float)
MINIMUMS = np.array([25.0, 15.0, 20.0, 10.0], dtype=float)


def solve_simple_budget(
    budget: float = 100.0,
    min_h: float = 20.0,
    strategic_min_share: float = 0.35,
) -> tuple[pd.DataFrame, dict[str, float | bool | str]]:
    """Maximize GDP gain for a 4-item digital investment LP.

    Units follow the teaching exercise: budget is in trillion VND and the
    objective coefficients are GDP gain per one unit of investment.
    """

    minimums = MINIMUMS.copy()
    minimums[2] = min_h
    c = -OBJECTIVE_COEFFICIENTS
    a_ub = [
        [1.0, 1.0, 1.0, 1.0],
        [-1.0, 0.0, 0.0, 0.0],
        [0.0, -1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, 0.0],
        [0.0, 0.0, 0.0, -1.0],
        [strategic_min_share, -(1 - strategic_min_share), strategic_min_share, -(1 - strategic_min_share)],
    ]
    b_ub = [budget, -minimums[0], -minimums[1], -minimums[2], -minimums[3], 0.0]
    res = linprog(c, A_ub=np.array(a_ub), b_ub=np.array(b_ub), bounds=[(0, None)] * 4, method="highs")
    if not res.success:
        return pd.DataFrame(), {"success": False, "status": res.message, "objective": 0.0, "budget_used": 0.0}

    x = res.x
    out = pd.DataFrame(
        {
            "item": ITEMS_B2,
            "item_label": [ITEM_LABELS_B2[i] for i in ITEMS_B2],
            "allocation_trillion_VND": x,
            "minimum_trillion_VND": minimums,
            "beta": OBJECTIVE_COEFFICIENTS,
            "gdp_gain": x * OBJECTIVE_COEFFICIENTS,
        }
    )
    summary = {
        "success": True,
        "status": res.message,
        "objective": float(-res.fun),
        "budget_used": float(x.sum()),
        "strategic_share": float((x[1] + x[3]) / x.sum()),
        "shadow_budget": float(res.ineqlin.marginals[0] * -1) if res.ineqlin.marginals is not None else 0.0,
    }
    return out, summary


def solve_simple_budget_pulp(
    budget: float = 100.0,
    min_h: float = 20.0,
    strategic_min_share: float = 0.35,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float | bool | str]]:
    """Solve exercise 2 with PuLP/CBC and report dual values.

    The model is continuous, so CBC returns shadow prices for the active LP
    constraints through ``constraint.pi``. These dual values are the marginal
    value of relaxing each constraint by one unit in the maximization model.
    """

    minimums = MINIMUMS.copy()
    minimums[2] = min_h
    model = pulp.LpProblem("Bai2_Digital_Budget", pulp.LpMaximize)
    x = pulp.LpVariable.dicts("x", ITEMS_B2, lowBound=0, cat="Continuous")

    model += pulp.lpSum(OBJECTIVE_COEFFICIENTS[i] * x[item] for i, item in enumerate(ITEMS_B2)), "GDP_gain"
    model += pulp.lpSum(x[item] for item in ITEMS_B2) <= budget, "C1_total_budget"
    for i, item in enumerate(ITEMS_B2):
        model += x[item] >= minimums[i], f"C_min_{item}"
    model += (
        strategic_min_share * (x["I"] + x["H"]) <= (1 - strategic_min_share) * (x["D"] + x["R&D"]),
        "C6_strategic_share",
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    status = pulp.LpStatus[model.status]
    if status != "Optimal":
        return pd.DataFrame(), pd.DataFrame(), {"success": False, "status": status, "objective": 0.0, "budget_used": 0.0}

    values = np.array([pulp.value(x[item]) for item in ITEMS_B2], dtype=float)
    allocation = pd.DataFrame(
        {
            "item": ITEMS_B2,
            "item_label": [ITEM_LABELS_B2[i] for i in ITEMS_B2],
            "allocation_trillion_VND": values,
            "minimum_trillion_VND": minimums,
            "beta": OBJECTIVE_COEFFICIENTS,
            "gdp_gain": values * OBJECTIVE_COEFFICIENTS,
        }
    )
    duals = []
    for name, constraint in model.constraints.items():
        duals.append(
            {
                "constraint": name,
                "shadow_price": float(getattr(constraint, "pi", 0.0) or 0.0),
                "slack": float(getattr(constraint, "slack", 0.0) or 0.0),
            }
        )
    summary = {
        "success": True,
        "status": status,
        "objective": float(pulp.value(model.objective)),
        "budget_used": float(values.sum()),
        "strategic_share": float((values[1] + values[3]) / values.sum()),
        "shadow_budget": float(next((d["shadow_price"] for d in duals if d["constraint"] == "C1_total_budget"), 0.0)),
    }
    return allocation, pd.DataFrame(duals), summary


def budget_curve(start: float = 80.0, stop: float = 140.0, step: float = 5.0) -> pd.DataFrame:
    """Compute Z*(B) for sensitivity analysis."""

    rows = []
    for budget in np.arange(start, stop + 1e-9, step):
        _, summary = solve_simple_budget(float(budget))
        rows.append({"budget": budget, "objective": summary["objective"], "feasible": summary["success"]})
    return pd.DataFrame(rows)


def budget_sensitivity_cases(budgets: tuple[float, ...] = (100.0, 120.0, 140.0)) -> pd.DataFrame:
    """Return the exact B = 100, 120, 140 sensitivity table requested in 2.4.3."""

    rows = []
    base_objective: float | None = None
    previous_objective: float | None = None
    for budget in budgets:
        allocation, _duals, summary = solve_simple_budget_pulp(budget=float(budget), min_h=20.0)
        objective = float(summary["objective"])
        if base_objective is None:
            base_objective = objective
        rows.append(
            {
                "budget_B_trillion_VND": float(budget),
                "feasible": bool(summary["success"]),
                "objective_Z_star": objective,
                "delta_vs_B100": objective - base_objective,
                "marginal_delta_vs_previous": np.nan if previous_objective is None else objective - previous_objective,
                "shadow_price_budget": float(summary.get("shadow_budget", 0.0)),
                "x_I": float(allocation.loc[allocation["item"] == "I", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
                "x_D": float(allocation.loc[allocation["item"] == "D", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
                "x_H": float(allocation.loc[allocation["item"] == "H", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
                "x_R&D": float(allocation.loc[allocation["item"] == "R&D", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
            }
        )
        previous_objective = objective
    return pd.DataFrame(rows)


def human_capital_priority_case() -> pd.DataFrame:
    """Compare the base model with the x3 >= 30 human-capital case in 2.4.4."""

    rows = []
    base_objective: float | None = None
    for label, min_h in (("Base x3 >= 20", 20.0), ("Priority x3 >= 30", 30.0)):
        allocation, _duals, summary = solve_simple_budget_pulp(budget=100.0, min_h=min_h)
        objective = float(summary["objective"])
        if base_objective is None:
            base_objective = objective
        rows.append(
            {
                "case": label,
                "x3_min_human_capital": min_h,
                "feasible": bool(summary["success"]),
                "objective_Z_star": objective,
                "delta_Z_vs_base": objective - base_objective,
                "budget_used": float(summary["budget_used"]),
                "x_I": float(allocation.loc[allocation["item"] == "I", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
                "x_D": float(allocation.loc[allocation["item"] == "D", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
                "x_H": float(allocation.loc[allocation["item"] == "H", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
                "x_R&D": float(allocation.loc[allocation["item"] == "R&D", "allocation_trillion_VND"].iloc[0]) if not allocation.empty else np.nan,
            }
        )
    return pd.DataFrame(rows)
