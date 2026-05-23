"""AI labor-market impact model from exercise 9."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pulp

from .constants import LABOR_PARAMETERS


def _labor_base(sectors: pd.DataFrame) -> pd.DataFrame:
    names = LABOR_PARAMETERS["include_sector_names"]
    df = sectors[sectors["sector_name_en"].isin(names)].copy()
    df["_order"] = df["sector_name_en"].map({name: i for i, name in enumerate(names)})
    df = df.sort_values("_order").drop(columns="_order").reset_index(drop=True)
    return df


def solve_labor_allocation(
    sectors: pd.DataFrame,
    budget: float = 30000.0,
    sector_cap: float | None = 6500.0,
    max_displaced_share: float | None = None,
    ai_budget: float | None = None,
    h_budget: float | None = None,
) -> tuple[pd.DataFrame, dict[str, float | bool | str]]:
    """Maximize total net jobs with PuLP/CBC as required by exercise 9."""

    base = _labor_base(sectors)
    risk = LABOR_PARAMETERS["risk"]
    a1 = LABOR_PARAMETERS["a1"]
    b1 = LABOR_PARAMETERS["b1"]
    c1 = LABOR_PARAMETERS["c1"]
    d1 = LABOR_PARAMETERS["d1"]
    n = len(base)

    ai_net_coef = a1 - c1 * risk
    h_net_coef = b1

    upper = None if sector_cap is None else float(sector_cap)
    model = pulp.LpProblem("VN_AI_Labor_NetJob", pulp.LpMaximize)
    x_ai_var = pulp.LpVariable.dicts("x_AI", range(n), lowBound=0, upBound=upper, cat="Continuous")
    x_h_var = pulp.LpVariable.dicts("x_H", range(n), lowBound=0, upBound=upper, cat="Continuous")
    model += pulp.lpSum(ai_net_coef[i] * x_ai_var[i] + h_net_coef[i] * x_h_var[i] for i in range(n)), "total_net_jobs"
    model += pulp.lpSum(x_ai_var[i] + x_h_var[i] for i in range(n)) <= budget, "C1_total_budget"
    if ai_budget is not None:
        model += pulp.lpSum(x_ai_var[i] for i in range(n)) <= float(ai_budget), "C1a_ai_budget"
    if h_budget is not None:
        model += pulp.lpSum(x_h_var[i] for i in range(n)) <= float(h_budget), "C1b_h_budget"
    for i in range(n):
        model += ai_net_coef[i] * x_ai_var[i] + h_net_coef[i] * x_h_var[i] >= 0, f"C2_non_negative_netjob_{i}"
        model += c1[i] * risk[i] * x_ai_var[i] <= d1[i] * x_h_var[i], f"C3_retraining_capacity_{i}"
        if max_displaced_share is not None:
            model += c1[i] * risk[i] * x_ai_var[i] <= max_displaced_share * base.loc[i, "labor_million"] * 1_000_000, f"C4_displaced_cap_{i}"
    model.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[model.status]
    if status != "Optimal":
        return pd.DataFrame(), {"success": False, "status": status, "solver": "PuLP/CBC", "total_net_jobs": 0.0, "budget_used": 0.0}

    x_ai = np.array([pulp.value(x_ai_var[i]) or 0.0 for i in range(n)], dtype=float)
    x_h = np.array([pulp.value(x_h_var[i]) or 0.0 for i in range(n)], dtype=float)
    new_jobs = a1 * x_ai
    upgraded_jobs = b1 * x_h
    displaced = c1 * risk * x_ai
    retraining_capacity = d1 * x_h
    net_jobs = new_jobs + upgraded_jobs - displaced
    out = base[["sector_name_en", "sector_name_vi", "labor_million", "automation_risk_pct"]].copy()
    out["x_AI_trillion_VND"] = x_ai
    out["x_H_trillion_VND"] = x_h
    out["new_jobs"] = new_jobs
    out["upgraded_jobs"] = upgraded_jobs
    out["displaced_jobs"] = displaced
    out["retraining_capacity"] = retraining_capacity
    out["net_jobs"] = net_jobs
    out["net_jobs_per_trillion"] = net_jobs / np.maximum(x_ai + x_h, 1e-9)
    summary = {
        "success": True,
        "status": status,
        "solver": "PuLP/CBC",
        "total_net_jobs": float(net_jobs.sum()),
        "budget_used": float((x_ai + x_h).sum()),
        "ai_budget_used": float(x_ai.sum()),
        "h_budget_used": float(x_h.sum()),
        "total_displaced_jobs": float(displaced.sum()),
        "total_retraining_capacity": float(retraining_capacity.sum()),
    }
    return out.sort_values("net_jobs", ascending=False).reset_index(drop=True), summary


def manufacturing_retraining_threshold(x_ai: float, manufacturing_index: int = 1) -> dict[str, float]:
    """Minimum training investment for manufacturing to keep NetJob non-negative."""

    risk = LABOR_PARAMETERS["risk"][manufacturing_index]
    a1 = LABOR_PARAMETERS["a1"][manufacturing_index]
    b1 = LABOR_PARAMETERS["b1"][manufacturing_index]
    c1 = LABOR_PARAMETERS["c1"][manufacturing_index]
    d1 = LABOR_PARAMETERS["d1"][manufacturing_index]
    netjob_need = max(0.0, ((c1 * risk - a1) * x_ai) / b1)
    retraining_need = (c1 * risk * x_ai) / d1
    return {
        "x_AI_trillion_VND": float(x_ai),
        "x_H_min_for_netjob": float(netjob_need),
        "x_H_min_for_retraining_capacity": float(retraining_need),
        "x_H_required": float(max(netjob_need, retraining_need)),
    }


def manufacturing_threshold_at_max_ai(sector_cap: float = 6500.0, manufacturing_index: int = 1) -> dict[str, float]:
    """Exercise 9.4.2 threshold when manufacturing AI investment is maximal."""

    out = manufacturing_retraining_threshold(float(sector_cap), manufacturing_index=manufacturing_index)
    out["case"] = "Manufacturing x_AI at sector_cap"
    return out


def vulnerable_labor_flows(labor_result: pd.DataFrame) -> pd.DataFrame:
    """Return Sankey-ready flows for vulnerable sectors 1, 3 and 4."""

    vulnerable = ["Agriculture-Forestry-Fishery", "Construction", "Wholesale-Retail"]
    df = labor_result[labor_result["sector_name_en"].isin(vulnerable)].copy()
    rows = []
    for _, row in df.iterrows():
        source = row["sector_name_vi"]
        rows.extend(
            [
                {"source": source, "target": "Việc mới do AI", "value": max(0.0, row["new_jobs"])},
                {"source": source, "target": "Nâng cấp kỹ năng", "value": max(0.0, row["upgraded_jobs"])},
                {"source": source, "target": "Nguy cơ bị thay thế", "value": max(0.0, row["displaced_jobs"])},
            ]
        )
    return pd.DataFrame(rows)


def labor_markov_chain(labor_result: pd.DataFrame, years: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate labor transitions with a simple Markov chain for M4.

    States are routine jobs, upskilled jobs and displaced workers. Transition
    probabilities are calibrated from each sector's optimized AI and retraining
    outcomes, so the Markov chain remains tied to exercise 9 rather than being a
    separate illustrative add-on.
    """

    rows = []
    matrices = []
    for _, row in labor_result.iterrows():
        labor = float(row["labor_million"]) * 1_000_000
        displaced_rate = min(0.35, max(0.0, float(row["displaced_jobs"]) / max(labor, 1.0)))
        upskill_rate = min(0.45, max(0.0, float(row["upgraded_jobs"]) / max(labor, 1.0)))
        retraining_rate = min(0.90, max(0.05, float(row["retraining_capacity"]) / max(float(row["displaced_jobs"]), 1.0)))
        routine_stay = max(0.0, 1.0 - displaced_rate - upskill_rate)
        transition = np.array(
            [
                [routine_stay, upskill_rate, displaced_rate],
                [0.01, 0.97, 0.02],
                [0.00, retraining_rate, 1.0 - retraining_rate],
            ],
            dtype=float,
        )
        transition = transition / transition.sum(axis=1, keepdims=True)
        state = np.array([labor, 0.0, 0.0], dtype=float)
        for year in range(2026, 2026 + years):
            rows.extend(
                [
                    {"year": year, "sector_name_vi": row["sector_name_vi"], "state": "Lao động phổ thông", "workers": state[0]},
                    {"year": year, "sector_name_vi": row["sector_name_vi"], "state": "Đã nâng kỹ năng", "workers": state[1]},
                    {"year": year, "sector_name_vi": row["sector_name_vi"], "state": "Bị thay thế/chờ đào tạo", "workers": state[2]},
                ]
            )
            state = state @ transition
        matrices.append(
            {
                "sector_name_vi": row["sector_name_vi"],
                "routine_to_routine": transition[0, 0],
                "routine_to_upskilled": transition[0, 1],
                "routine_to_displaced": transition[0, 2],
                "displaced_to_upskilled": transition[2, 1],
            }
        )
    return pd.DataFrame(rows), pd.DataFrame(matrices)
