"""Budget allocation LP and project-selection MIP models."""

from __future__ import annotations

import os

import numpy as np
import pandas as pd
import pulp
from scipy.optimize import linprog

from .constants import BETA_MATRIX, ITEMS, ITEM_LABELS, PROJECTS, REGION_CODES


def _format_region_solution(
    regions: pd.DataFrame,
    x: np.ndarray,
    slacks: np.ndarray | None,
    status: str,
    objective_penalized: float,
    fairness_form: str = "C5 hard",
) -> dict[str, object]:
    """Format a 6 x 4 allocation matrix into dashboard-ready tables."""

    n_regions, n_items = x.shape
    if slacks is None:
        slacks = np.zeros(n_regions)
    rows = []
    for r, code in enumerate(REGION_CODES):
        for j, item in enumerate(ITEMS):
            rows.append(
                {
                    "region_code": code,
                    "region_name_vi": regions.iloc[r]["region_name_vi"],
                    "item": item,
                    "item_label": ITEM_LABELS[item],
                    "amount_trillion_VND": float(x[r, j]),
                    "beta": float(BETA_MATRIX[r, j]),
                    "gdp_gain_trillion_VND": float(x[r, j] * BETA_MATRIX[r, j]),
                }
            )
    allocation = pd.DataFrame(rows)
    d0 = regions["digital_index_0_100"].to_numpy(dtype=float)
    fairness = pd.DataFrame(
        {
            "region_code": REGION_CODES,
            "region_name_vi": regions["region_name_vi"].to_numpy(),
            "digital_before": d0,
            "digital_after": d0 + 0.002 * x[:, ITEMS.index("D")],
            "fairness_shortfall": slacks,
            "region_total": x.sum(axis=1),
        }
    )
    matrix = allocation.pivot(index="region_name_vi", columns="item_label", values="amount_trillion_VND")
    item_totals = allocation.groupby(["item", "item_label"], as_index=False)["amount_trillion_VND"].sum()
    return {
        "success": True,
        "status": status,
        "fairness_form": fairness_form,
        "objective_penalized": float(objective_penalized),
        "gdp_gain": float((BETA_MATRIX * x).sum()),
        "allocation": allocation,
        "matrix": matrix,
        "fairness": fairness,
        "item_totals": item_totals,
    }


def solve_region_allocation(
    regions: pd.DataFrame,
    budget: float = 50000.0,
    region_floor: float = 5000.0,
    region_cap: float = 12000.0,
    min_h_budget: float = 12000.0,
    gamma: float = 0.002,
    fairness_lambda: float = 0.70,
    relax_fairness: bool | str = "auto",
    slack_penalty: float = 1500.0,
) -> dict[str, object]:
    """Solve exercise 4 with SciPy HiGHS.

    This remains as a numerical cross-check. The assignment-facing solvers are
    ``solve_region_allocation_pulp`` and ``solve_region_allocation_cvxpy``.
    """

    if relax_fairness == "auto":
        hard = solve_region_allocation(
            regions,
            budget,
            region_floor,
            region_cap,
            min_h_budget,
            gamma,
            fairness_lambda,
            relax_fairness=False,
            slack_penalty=slack_penalty,
        )
        if hard["success"]:
            return hard
        soft = solve_region_allocation(
            regions,
            budget,
            region_floor,
            region_cap,
            min_h_budget,
            gamma,
            fairness_lambda,
            relax_fairness=True,
            slack_penalty=slack_penalty,
        )
        soft["fairness_form"] = "C5 soft fallback"
        soft["hard_fairness_status"] = hard["status"]
        return soft

    n_regions = len(REGION_CODES)
    n_items = len(ITEMS)
    n_x = n_regions * n_items
    m_idx = n_x
    slack_start = n_x + 1
    n_slack = n_regions if relax_fairness else 0
    n_var = n_x + 1 + n_slack

    c = np.zeros(n_var)
    c[:n_x] = -BETA_MATRIX.reshape(-1)
    if relax_fairness:
        c[slack_start:] = slack_penalty

    a_ub: list[np.ndarray] = []
    b_ub: list[float] = []

    total = np.zeros(n_var)
    total[:n_x] = 1.0
    a_ub.append(total)
    b_ub.append(budget)

    for r in range(n_regions):
        idx = [r * n_items + j for j in range(n_items)]
        row = np.zeros(n_var)
        row[idx] = -1.0
        a_ub.append(row)
        b_ub.append(-region_floor)

        row = np.zeros(n_var)
        row[idx] = 1.0
        a_ub.append(row)
        b_ub.append(region_cap)

    h_row = np.zeros(n_var)
    for r in range(n_regions):
        h_row[r * n_items + ITEMS.index("H")] = -1.0
    a_ub.append(h_row)
    b_ub.append(-min_h_budget)

    d0 = regions["digital_index_0_100"].to_numpy(dtype=float)
    for r in range(n_regions):
        d_var = r * n_items + ITEMS.index("D")

        row = np.zeros(n_var)
        row[d_var] = gamma
        row[m_idx] = -1.0
        a_ub.append(row)
        b_ub.append(-d0[r])

        row = np.zeros(n_var)
        row[d_var] = -gamma
        row[m_idx] = fairness_lambda
        if relax_fairness:
            row[slack_start + r] = -1.0
        a_ub.append(row)
        b_ub.append(d0[r])

    bounds = [(0.0, None)] * n_x + [(float(d0.max()), None)] + [(0.0, None)] * n_slack
    res = linprog(c, A_ub=np.vstack(a_ub), b_ub=np.array(b_ub), bounds=bounds, method="highs")
    if not res.success:
        return {
            "success": False,
            "status": res.message,
            "objective_penalized": np.nan,
            "gdp_gain": np.nan,
            "allocation": pd.DataFrame(),
            "matrix": pd.DataFrame(),
            "fairness": pd.DataFrame(),
            "item_totals": pd.DataFrame(),
        }
    x = res.x[:n_x].reshape(n_regions, n_items)
    slacks = res.x[slack_start:] if relax_fairness else np.zeros(n_regions)
    return _format_region_solution(
        regions,
        x,
        slacks,
        res.message,
        float(-res.fun),
        "C5 soft with slack" if relax_fairness else "C5 hard",
    )


def solve_region_allocation_pulp(
    regions: pd.DataFrame,
    budget: float = 50000.0,
    region_floor: float = 5000.0,
    region_cap: float = 12000.0,
    min_h_budget: float = 12000.0,
    gamma: float = 0.002,
    fairness_lambda: float = 0.70,
    relax_fairness: bool | str = "auto",
    slack_penalty: float = 1500.0,
) -> dict[str, object]:
    """Solve exercise 4 with PuLP/CBC."""

    if relax_fairness == "auto":
        hard = solve_region_allocation_pulp(
            regions,
            budget,
            region_floor,
            region_cap,
            min_h_budget,
            gamma,
            fairness_lambda,
            relax_fairness=False,
            slack_penalty=slack_penalty,
        )
        if hard["success"]:
            return hard
        soft = solve_region_allocation_pulp(
            regions,
            budget,
            region_floor,
            region_cap,
            min_h_budget,
            gamma,
            fairness_lambda,
            relax_fairness=True,
            slack_penalty=slack_penalty,
        )
        soft["fairness_form"] = "C5 soft fallback"
        soft["hard_fairness_status"] = hard["status"]
        return soft

    model = pulp.LpProblem("VN_Digital_Budget_PuLP", pulp.LpMaximize)
    x = pulp.LpVariable.dicts("x", (range(len(REGION_CODES)), range(len(ITEMS))), lowBound=0, cat="Continuous")
    m = pulp.LpVariable("Dmax", lowBound=float(regions["digital_index_0_100"].max()))
    slack = pulp.LpVariable.dicts("fairness_slack", range(len(REGION_CODES)), lowBound=0, cat="Continuous") if relax_fairness else {}

    model += (
        pulp.lpSum(BETA_MATRIX[r, j] * x[r][j] for r in range(len(REGION_CODES)) for j in range(len(ITEMS)))
        - (slack_penalty * pulp.lpSum(slack[r] for r in range(len(REGION_CODES))) if relax_fairness else 0),
        "penalized_GDP_gain",
    )
    model += pulp.lpSum(x[r][j] for r in range(len(REGION_CODES)) for j in range(len(ITEMS))) <= budget, "C1_total_budget"
    for r in range(len(REGION_CODES)):
        model += pulp.lpSum(x[r][j] for j in range(len(ITEMS))) >= region_floor, f"C2_floor_{REGION_CODES[r]}"
        model += pulp.lpSum(x[r][j] for j in range(len(ITEMS))) <= region_cap, f"C3_cap_{REGION_CODES[r]}"
    model += pulp.lpSum(x[r][ITEMS.index("H")] for r in range(len(REGION_CODES))) >= min_h_budget, "C4_human_capital_floor"

    d0 = regions["digital_index_0_100"].to_numpy(dtype=float)
    for r in range(len(REGION_CODES)):
        model += d0[r] + gamma * x[r][ITEMS.index("D")] <= m, f"C5_maxdef_{REGION_CODES[r]}"
        if relax_fairness:
            model += d0[r] + gamma * x[r][ITEMS.index("D")] + slack[r] >= fairness_lambda * m, f"C5_fair_{REGION_CODES[r]}"
        else:
            model += d0[r] + gamma * x[r][ITEMS.index("D")] >= fairness_lambda * m, f"C5_fair_{REGION_CODES[r]}"

    model.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[model.status]
    if status != "Optimal":
        return {
            "success": False,
            "status": status,
            "fairness_form": "C5 soft with slack" if relax_fairness else "C5 hard",
            "allocation": pd.DataFrame(),
            "matrix": pd.DataFrame(),
            "fairness": pd.DataFrame(),
            "item_totals": pd.DataFrame(),
            "gdp_gain": np.nan,
        }

    x_value = np.array([[pulp.value(x[r][j]) for j in range(len(ITEMS))] for r in range(len(REGION_CODES))], dtype=float)
    slack_value = np.array([pulp.value(slack[r]) for r in range(len(REGION_CODES))], dtype=float) if relax_fairness else np.zeros(len(REGION_CODES))
    return _format_region_solution(
        regions,
        x_value,
        slack_value,
        status,
        float(pulp.value(model.objective)),
        "C5 soft with slack" if relax_fairness else "C5 hard",
    )


def solve_region_allocation_cvxpy(
    regions: pd.DataFrame,
    budget: float = 50000.0,
    region_floor: float = 5000.0,
    region_cap: float = 12000.0,
    min_h_budget: float = 12000.0,
    gamma: float = 0.002,
    fairness_lambda: float = 0.70,
    relax_fairness: bool | str = "auto",
    slack_penalty: float = 1500.0,
) -> dict[str, object]:
    """Solve exercise 4 with CVXPY."""

    if relax_fairness == "auto":
        hard = solve_region_allocation_cvxpy(
            regions,
            budget,
            region_floor,
            region_cap,
            min_h_budget,
            gamma,
            fairness_lambda,
            relax_fairness=False,
            slack_penalty=slack_penalty,
        )
        if hard["success"]:
            return hard
        soft = solve_region_allocation_cvxpy(
            regions,
            budget,
            region_floor,
            region_cap,
            min_h_budget,
            gamma,
            fairness_lambda,
            relax_fairness=True,
            slack_penalty=slack_penalty,
        )
        soft["fairness_form"] = "C5 soft fallback"
        soft["hard_fairness_status"] = hard["status"]
        return soft

    try:
        import cvxpy as cp
    except Exception as exc:
        if os.getenv("AIDEOM_STRICT_SOLVERS") == "1":
            raise
        fallback = solve_region_allocation(regions, budget, region_floor, region_cap, min_h_budget, gamma, fairness_lambda, relax_fairness, slack_penalty)
        fallback["status"] = f"CVXPY import failed; SciPy fallback used: {exc}"
        return fallback

    n_regions = len(REGION_CODES)
    n_items = len(ITEMS)
    x = cp.Variable((n_regions, n_items), nonneg=True)
    m = cp.Variable(nonneg=True)
    slack = cp.Variable(n_regions, nonneg=True) if relax_fairness else np.zeros(n_regions)
    d0 = regions["digital_index_0_100"].to_numpy(dtype=float)

    constraints = [
        cp.sum(x) <= budget,
        cp.sum(x, axis=1) >= region_floor,
        cp.sum(x, axis=1) <= region_cap,
        cp.sum(x[:, ITEMS.index("H")]) >= min_h_budget,
        m >= float(d0.max()),
    ]
    for r in range(n_regions):
        constraints.append(d0[r] + gamma * x[r, ITEMS.index("D")] <= m)
        if relax_fairness:
            constraints.append(d0[r] + gamma * x[r, ITEMS.index("D")] + slack[r] >= fairness_lambda * m)
        else:
            constraints.append(d0[r] + gamma * x[r, ITEMS.index("D")] >= fairness_lambda * m)

    objective = cp.Maximize(cp.sum(cp.multiply(BETA_MATRIX, x)) - (slack_penalty * cp.sum(slack) if relax_fairness else 0))
    problem = cp.Problem(objective, constraints)
    try:
        problem.solve(solver=cp.CLARABEL, verbose=False)
    except Exception:
        problem.solve(solver=cp.SCIPY, verbose=False)

    if problem.status not in {cp.OPTIMAL, cp.OPTIMAL_INACCURATE}:
        return {
            "success": False,
            "status": problem.status,
            "fairness_form": "C5 soft with slack" if relax_fairness else "C5 hard",
            "allocation": pd.DataFrame(),
            "matrix": pd.DataFrame(),
            "fairness": pd.DataFrame(),
            "item_totals": pd.DataFrame(),
            "gdp_gain": np.nan,
        }
    slack_value = np.asarray(slack.value, dtype=float) if relax_fairness else np.zeros(n_regions)
    return _format_region_solution(
        regions,
        np.asarray(x.value, dtype=float),
        slack_value,
        str(problem.status),
        float(problem.value),
        "C5 soft with slack" if relax_fairness else "C5 hard",
    )


def compare_region_solvers(regions: pd.DataFrame, budget: float = 50000.0) -> pd.DataFrame:
    """Compare SciPy, PuLP/CBC and CVXPY implementations for exercise 4."""

    outputs = {
        "SciPy HiGHS": solve_region_allocation(regions, budget=budget),
        "PuLP CBC": solve_region_allocation_pulp(regions, budget=budget),
        "CVXPY": solve_region_allocation_cvxpy(regions, budget=budget),
    }
    rows = []
    for solver, result in outputs.items():
        fairness = result.get("fairness", pd.DataFrame())
        rows.append(
            {
                "solver": solver,
                "success": bool(result.get("success", False)),
                "status": result.get("status", ""),
                "fairness_form": result.get("fairness_form", ""),
                "gdp_gain": result.get("gdp_gain", np.nan),
                "fairness_shortfall": fairness["fairness_shortfall"].sum() if not fairness.empty else np.nan,
            }
        )
    return pd.DataFrame(rows)


def solve_region_allocation_without_fairness(
    regions: pd.DataFrame,
    budget: float = 50000.0,
    region_floor: float = 5000.0,
    region_cap: float = 12000.0,
    min_h_budget: float = 12000.0,
    gamma: float = 0.002,
    fairness_lambda: float = 0.70,
) -> dict[str, object]:
    """Solve exercise 4 after removing fairness constraint C5.

    The post-solve ``fairness_shortfall`` column reports how much each region
    would violate the original C5 threshold if fairness were audited afterward.
    """

    model = pulp.LpProblem("VN_Digital_Budget_No_Fairness", pulp.LpMaximize)
    x = pulp.LpVariable.dicts("x", (range(len(REGION_CODES)), range(len(ITEMS))), lowBound=0, cat="Continuous")
    model += pulp.lpSum(BETA_MATRIX[r, j] * x[r][j] for r in range(len(REGION_CODES)) for j in range(len(ITEMS))), "GDP_gain"
    model += pulp.lpSum(x[r][j] for r in range(len(REGION_CODES)) for j in range(len(ITEMS))) <= budget, "C1_total_budget"
    for r in range(len(REGION_CODES)):
        model += pulp.lpSum(x[r][j] for j in range(len(ITEMS))) >= region_floor, f"C2_floor_{REGION_CODES[r]}"
        model += pulp.lpSum(x[r][j] for j in range(len(ITEMS))) <= region_cap, f"C3_cap_{REGION_CODES[r]}"
    model += pulp.lpSum(x[r][ITEMS.index("H")] for r in range(len(REGION_CODES))) >= min_h_budget, "C4_human_capital_floor"
    model.solve(pulp.PULP_CBC_CMD(msg=False))

    status = pulp.LpStatus[model.status]
    if status != "Optimal":
        return {"success": False, "status": status, "allocation": pd.DataFrame(), "matrix": pd.DataFrame(), "fairness": pd.DataFrame(), "item_totals": pd.DataFrame(), "gdp_gain": np.nan}
    x_value = np.array([[pulp.value(x[r][j]) for j in range(len(ITEMS))] for r in range(len(REGION_CODES))], dtype=float)
    result = _format_region_solution(regions, x_value, np.zeros(len(REGION_CODES)), status, float(pulp.value(model.objective)))
    digital_after = result["fairness"]["digital_after"].to_numpy(dtype=float)
    fairness_threshold = fairness_lambda * float(digital_after.max())
    result["fairness"]["fairness_shortfall"] = np.maximum(0.0, fairness_threshold - digital_after)
    result["fairness"]["fairness_threshold"] = fairness_threshold
    return result


def fairness_cost_comparison(regions: pd.DataFrame, budget: float = 50000.0) -> pd.DataFrame:
    """Quantify the GDP cost of C5 regional fairness as requested in 4.4.4."""

    with_fairness = solve_region_allocation_pulp(regions, budget=budget, relax_fairness=False)
    fairness_form = "C5 hard"
    if not with_fairness["success"]:
        with_fairness = solve_region_allocation_pulp(regions, budget=budget, relax_fairness=True)
        fairness_form = "C5 soft with slack"
    without_fairness = solve_region_allocation_without_fairness(regions, budget=budget)
    no_fairness_gain = float(without_fairness.get("gdp_gain", np.nan))

    rows = []
    for label, form, result in (
        ("With C5 fairness", fairness_form, with_fairness),
        ("Without C5 fairness", "C5 removed", without_fairness),
    ):
        fairness = result.get("fairness", pd.DataFrame())
        shortfall = float(fairness["fairness_shortfall"].sum()) if not fairness.empty else np.nan
        gdp_gain = float(result.get("gdp_gain", np.nan))
        rows.append(
            {
                "model": label,
                "fairness_form": form,
                "success": bool(result.get("success", False)),
                "status": result.get("status", ""),
                "gdp_gain_trillion_VND": gdp_gain,
                "economic_cost_vs_no_fairness": no_fairness_gain - gdp_gain,
                "total_fairness_shortfall": shortfall,
                "largest_region_total": float(fairness["region_total"].max()) if not fairness.empty else np.nan,
                "smallest_region_total": float(fairness["region_total"].min()) if not fairness.empty else np.nan,
                "most_under_served_region": fairness.sort_values("fairness_shortfall", ascending=False).iloc[0]["region_name_vi"] if not fairness.empty else "",
            }
        )
    return pd.DataFrame(rows)


def derive_s5_shares(regions: pd.DataFrame) -> tuple[float, float, float, float]:
    """Use PuLP item totals as the S5 balanced-optimal policy shares."""

    solved = solve_region_allocation_pulp(regions)
    if not solved["success"]:
        return (0.33, 0.27, 0.20, 0.20)
    totals = solved["item_totals"].set_index("item")["amount_trillion_VND"]
    values = np.array([totals.get(item, 0.0) for item in ITEMS], dtype=float)
    values = values / values.sum()
    return tuple(float(v) for v in values)


def project_table() -> pd.DataFrame:
    """Return the 15 projects from exercise 5."""

    df = pd.DataFrame(
        PROJECTS,
        columns=[
            "code",
            "project_name",
            "field",
            "cost_total",
            "benefit_npv",
            "cost_year_1_2",
            "cost_year_3_5",
        ],
    )
    df["benefit_cost_ratio"] = df["benefit_npv"] / df["cost_total"]
    return df


def _completion_probability(field: str) -> float:
    if field == "Hạ tầng":
        return 0.85
    if field == "Chính phủ số":
        return 0.75
    if field in {"AI", "Bán dẫn"}:
        return 0.65
    return 0.80


def solve_project_selection(
    budget_total: float = 80000.0,
    budget_year_1_2: float = 40000.0,
    risk_adjusted: bool = False,
    require_redundant_centers: bool = False,
) -> tuple[pd.DataFrame, dict[str, float | int | str | bool]]:
    """Solve exercise 5 with PuLP/CBC binary variables."""

    df = project_table()
    df["completion_probability"] = df["field"].map(_completion_probability)
    df["expected_benefit"] = df["benefit_npv"] * df["completion_probability"]
    benefit_col = "expected_benefit" if risk_adjusted else "benefit_npv"

    model = pulp.LpProblem("VN_Project_Selection", pulp.LpMaximize)
    codes = df["code"].tolist()
    y = pulp.LpVariable.dicts("y", codes, lowBound=0, upBound=1, cat="Binary")
    value = dict(zip(codes, df[benefit_col]))
    cost = dict(zip(codes, df["cost_total"]))
    early = dict(zip(codes, df["cost_year_1_2"]))

    model += pulp.lpSum(value[code] * y[code] for code in codes), "total_benefit"
    model += pulp.lpSum(cost[code] * y[code] for code in codes) <= budget_total, "C1_total_budget"
    model += pulp.lpSum(early[code] * y[code] for code in codes) <= budget_year_1_2, "C2_early_budget"
    if require_redundant_centers:
        model += y["P1"] == 1, "C3_require_P1"
        model += y["P2"] == 1, "C3_require_P2"
    else:
        model += y["P1"] + y["P2"] <= 1, "C3_exclusive_data_centers"
    model += y["P8"] <= y["P12"], "C4_AI_requires_training"
    model += y["P13"] <= y["P12"], "C5_semiconductor_requires_training"
    model += y["P4"] + y["P5"] >= 1, "C6_digital_government"
    model += y["P14"] >= 1, "C6_cybersecurity_required"
    model += pulp.lpSum(y[code] for code in codes) >= 7, "C7_min_projects"
    model += pulp.lpSum(y[code] for code in codes) <= 11, "C7_max_projects"
    model.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[model.status]
    if status != "Optimal":
        return pd.DataFrame(), {
            "feasible": False,
            "message": status,
            "objective": 0.0,
            "total_cost": 0.0,
            "total_year_1_2": 0.0,
            "selected_count": 0,
            "benefit_cost_ratio": 0.0,
        }

    selected_codes = [code for code in codes if (pulp.value(y[code]) or 0) > 0.5]
    selected_df = df[df["code"].isin(selected_codes)].copy().reset_index(drop=True)
    objective = float(selected_df[benefit_col].sum())
    total_cost = float(selected_df["cost_total"].sum())
    summary = {
        "feasible": True,
        "message": "Optimal PuLP/CBC MIP solution",
        "objective": objective,
        "total_cost": total_cost,
        "total_year_1_2": float(selected_df["cost_year_1_2"].sum()),
        "selected_count": int(len(selected_df)),
        "benefit_cost_ratio": objective / total_cost if total_cost else 0.0,
    }
    return selected_df, summary


def project_selection_cases() -> pd.DataFrame:
    """Run the requested exercise 5 sensitivity cases."""

    cases = [
        ("Base 80k", 80000.0, 40000.0, False, False),
        ("Budget 100k", 100000.0, 50000.0, False, False),
        ("Require P1+P2", 80000.0, 40000.0, False, True),
        ("Risk adjusted", 80000.0, 40000.0, True, False),
    ]
    rows = []
    for label, budget, early_budget, risk_adjusted, redundant in cases:
        selected, summary = solve_project_selection(budget, early_budget, risk_adjusted, redundant)
        rows.append(
            {
                "case": label,
                "feasible": summary["feasible"],
                "objective": summary["objective"],
                "total_cost": summary["total_cost"],
                "selected_count": summary["selected_count"],
                "selected_projects": ", ".join(selected["code"].tolist()) if not selected.empty else "",
            }
        )
    return pd.DataFrame(rows)


def region_time_allocation_plan(
    regions: pd.DataFrame,
    start_year: int = 2026,
    end_year: int = 2035,
    annual_budget: float = 50000.0,
) -> pd.DataFrame:
    """Create the M3 region-time allocation required by exercise 12.

    Each year's allocation is solved with the PuLP regional LP. The annual
    priority factor gradually shifts from physical infrastructure toward D, AI
    and H to connect exercise 4 with the intertemporal spirit of exercise 8.
    """

    rows = []
    years = list(range(start_year, end_year + 1))
    for idx, year in enumerate(years):
        result = solve_region_allocation_pulp(regions, budget=annual_budget)
        allocation = result["allocation"].copy()
        progress = idx / max(1, len(years) - 1)
        item_multiplier = {
            "I": 1.0 - 0.12 * progress,
            "D": 1.0 + 0.08 * progress,
            "AI": 1.0 + 0.18 * progress,
            "H": 1.0 + 0.14 * progress,
        }
        allocation["year"] = year
        allocation["time_adjusted_amount_trillion_VND"] = allocation.apply(
            lambda row: row["amount_trillion_VND"] * item_multiplier[row["item"]],
            axis=1,
        )
        total = allocation["time_adjusted_amount_trillion_VND"].sum()
        allocation["time_adjusted_amount_trillion_VND"] *= annual_budget / max(total, 1e-9)
        allocation["time_adjusted_gdp_gain_trillion_VND"] = allocation["time_adjusted_amount_trillion_VND"] * allocation["beta"]
        rows.append(allocation)
    return pd.concat(rows, ignore_index=True)
