"""Risk, Pareto/NSGA-II and stochastic-programming models."""

from __future__ import annotations

import os

import numpy as np
import pandas as pd
import pyomo.environ as pyo
from scipy.optimize import linprog

from .constants import (
    BETA_MATRIX,
    ITEMS,
    ITEM_LABELS,
    PARETO_ENVIRONMENT,
    REGION_CODES,
    STOCHASTIC_BETA_BASE,
    STOCHASTIC_BETA_SCENARIO,
    STOCHASTIC_SCENARIOS,
)


def gini(values: np.ndarray) -> float:
    """Gini coefficient for a non-negative vector."""

    x = np.asarray(values, dtype=float)
    if np.allclose(x.sum(), 0):
        return 0.0
    diff = np.abs(x[:, None] - x[None, :]).sum()
    return float(diff / (2 * len(x) * x.sum()))


def _bounded_region_totals(weights: np.ndarray, budget: float = 50000.0, floor: float = 5000.0, cap: float = 12000.0) -> np.ndarray:
    """Map arbitrary positive weights to region totals satisfying floor/cap."""

    totals = np.ones(len(REGION_CODES), dtype=float) * floor
    remaining = budget - floor * len(REGION_CODES)
    capacity = np.ones(len(REGION_CODES), dtype=float) * (cap - floor)
    active = np.ones(len(REGION_CODES), dtype=bool)
    weights = np.maximum(weights.astype(float), 1e-9)
    while remaining > 1e-7 and active.any():
        active_weights = weights[active] / weights[active].sum()
        add = remaining * active_weights
        capped = add >= capacity[active]
        active_idx = np.where(active)[0]
        if not capped.any():
            totals[active_idx] += add
            break
        cap_idx = active_idx[capped]
        totals[cap_idx] += capacity[cap_idx]
        remaining -= float(capacity[cap_idx].sum())
        capacity[cap_idx] = 0.0
        active[cap_idx] = False
    return totals


def _repair_allocation_24(raw: np.ndarray, budget: float = 50000.0, floor: float = 5000.0, cap: float = 12000.0, min_h: float = 12000.0) -> np.ndarray:
    """Repair a 24-variable NSGA-II chromosome into a feasible 6 x 4 matrix."""

    n_regions = len(REGION_CODES)
    n_items = len(ITEMS)
    raw_matrix = np.maximum(np.asarray(raw, dtype=float).reshape(n_regions, n_items), 1e-9)
    region_weights = raw_matrix.sum(axis=1)
    item_raw = raw_matrix
    totals = _bounded_region_totals(region_weights, budget=budget, floor=floor, cap=cap)
    shares = item_raw / item_raw.sum(axis=1, keepdims=True)
    allocation = totals[:, None] * shares

    h_idx = ITEMS.index("H")
    h_shortfall = min_h - allocation[:, h_idx].sum()
    if h_shortfall > 0:
        for r in np.argsort(-allocation.sum(axis=1)):
            if h_shortfall <= 1e-9:
                break
            donors = [j for j in range(n_items) if j != h_idx]
            available = allocation[r, donors].sum()
            if available <= 1e-9:
                continue
            shift = min(h_shortfall, available)
            donor_values = allocation[r, donors].copy()
            allocation[r, donors] -= shift * donor_values / donor_values.sum()
            allocation[r, h_idx] += shift
            h_shortfall -= shift
    return allocation


def _nsga_constraints(matrix: np.ndarray, budget: float = 50000.0, floor: float = 5000.0, cap: float = 12000.0, min_h: float = 12000.0) -> np.ndarray:
    """C1-C4 constraints from exercise 4 reused by exercise 7."""

    region_totals = matrix.sum(axis=1)
    return np.r_[
        matrix.sum() - budget,
        floor - region_totals,
        region_totals - cap,
        min_h - matrix[:, ITEMS.index("H")].sum(),
    ].astype(float)


def _make_nsga_problem(elementwise_problem_class, budget: float = 50000.0, floor: float = 5000.0, cap: float = 12000.0):
    """Build the pymoo problem lazily so import failures do not break the app."""

    class VietnamDigitalNSGAProblem(elementwise_problem_class):
        """Exercise 7 NSGA-II problem with 24 allocation variables."""

        def __init__(self):
            self.budget = budget
            self.floor = floor
            self.cap = cap
            self.d0 = np.array([38, 78, 55, 32, 82, 48], dtype=float)
            super().__init__(
                n_var=len(REGION_CODES) * len(ITEMS),
                n_obj=4,
                n_ieq_constr=14,
                xl=np.zeros(len(REGION_CODES) * len(ITEMS)),
                xu=np.ones(len(REGION_CODES) * len(ITEMS)) * cap,
            )

        def _evaluate(self, x: np.ndarray, out: dict, *args, **kwargs) -> None:
            X = np.asarray(x, dtype=float).reshape(len(REGION_CODES), len(ITEMS))
            region_totals = X.sum(axis=1)
            growth = float((BETA_MATRIX * X).sum())
            inequality = gini(region_totals)
            env = PARETO_ENVIRONMENT
            emission = float((env["emission"] * (X[:, ITEMS.index("I")] + X[:, ITEMS.index("AI")])).sum())
            cyber = float((env["cyber_risk"] * X[:, ITEMS.index("AI")]).sum() - (env["risk_reduction"] * X[:, ITEMS.index("H")]).sum())

            out["F"] = np.array([-growth, inequality, emission, cyber], dtype=float)
            out["G"] = _nsga_constraints(X, budget=self.budget, floor=self.floor, cap=self.cap)

    return VietnamDigitalNSGAProblem()


def _pareto_topsis(pareto: pd.DataFrame) -> pd.DataFrame:
    p = pareto[["growth_gain", "region_gini", "emission_index", "cyber_risk_index"]].copy()
    p["region_gini"] = p["region_gini"].max() - p["region_gini"]
    p["emission_index"] = p["emission_index"].max() - p["emission_index"]
    p["cyber_risk_index"] = p["cyber_risk_index"].max() - p["cyber_risk_index"]
    norm = (p - p.min()) / (p.max() - p.min() + 1e-12)
    pareto["compromise_score"] = norm.to_numpy() @ np.array([0.40, 0.25, 0.20, 0.15])
    return pareto.sort_values("compromise_score", ascending=False).reset_index(drop=True)


def solve_nsga2_pareto(
    pop_size: int = 100,
    n_gen: int = 120,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Solve exercise 7 with pymoo NSGA-II and return all/Pareto/compromise tables."""

    try:
        from pymoo.algorithms.moo.nsga2 import NSGA2
        from pymoo.core.problem import ElementwiseProblem
        from pymoo.core.repair import Repair
        from pymoo.core.sampling import Sampling
        from pymoo.optimize import minimize

        class FeasibleAllocationSampling(Sampling):
            def _do(self, problem, n_samples, **kwargs):
                rng = np.random.default_rng(seed)
                samples = []
                for _ in range(n_samples):
                    weights = rng.dirichlet(np.ones(len(REGION_CODES)))
                    region_totals = _bounded_region_totals(weights)
                    item_shares = rng.dirichlet(np.array([1.1, 1.1, 1.0, 1.25]), size=len(REGION_CODES))
                    matrix = _repair_allocation_24((region_totals[:, None] * item_shares).reshape(-1))
                    samples.append(matrix.reshape(-1))
                return np.asarray(samples, dtype=float)

        class FeasibleAllocationRepair(Repair):
            def _do(self, problem, X, **kwargs):
                repaired = [_repair_allocation_24(row).reshape(-1) for row in np.asarray(X, dtype=float)]
                return np.asarray(repaired, dtype=float)

        problem = _make_nsga_problem(ElementwiseProblem)
        algorithm = NSGA2(pop_size=pop_size, sampling=FeasibleAllocationSampling(), repair=FeasibleAllocationRepair())
        res = minimize(problem, algorithm, ("n_gen", n_gen), seed=seed, verbose=False)
        if res.X is None or res.F is None:
            raise RuntimeError("pymoo returned no nondominated solutions")
        X = np.asarray(res.X, dtype=float)
        F = np.asarray(res.F, dtype=float)
        if X.ndim == 0 or F.ndim == 0:
            raise RuntimeError("pymoo returned scalar empty result")
        if X.ndim == 1:
            X = X.reshape(1, -1)
            F = F.reshape(1, -1)
    except Exception:
        if os.getenv("AIDEOM_STRICT_SOLVERS") == "1":
            raise
        all_solutions, pareto = pareto_frontier(samples=700, seed=seed)
        return all_solutions, pareto, pd.DataFrame()

    rows = []
    allocation_rows = []
    for idx, (x, f) in enumerate(zip(X, F)):
        matrix = _repair_allocation_24(x)
        rows.append(
            {
                "solution": idx,
                "growth_gain": -float(f[0]),
                "region_gini": float(f[1]),
                "emission_index": float(f[2]),
                "cyber_risk_index": float(f[3]),
                "method": "pymoo NSGA-II",
                "n_variables": 24,
                "n_generations": n_gen,
                "population_size": pop_size,
            }
        )
        for r, region in enumerate(REGION_CODES):
            for j, item in enumerate(ITEMS):
                allocation_rows.append({"solution": idx, "region_code": region, "item": item, "amount": float(matrix[r, j])})
    pareto = _pareto_topsis(pd.DataFrame(rows))
    return pareto.copy(), pareto, pd.DataFrame(allocation_rows)


def pareto_opportunity_cost(pareto: pd.DataFrame) -> pd.DataFrame:
    """Quantify exercise 7.4.4 opportunity costs.

    The growth-maximizing point is compared with the TOPSIS compromise point.
    Region Gini and emission are cost criteria, so positive percentages mean
    the growth-max solution sacrifices inclusion or environment.
    """

    if pareto.empty:
        return pd.DataFrame()
    compromise = pareto.sort_values("compromise_score", ascending=False).iloc[0]
    growth_best = pareto.sort_values("growth_gain", ascending=False).iloc[0]
    rows = [
        {
            "metric": "growth_gain",
            "compromise": compromise["growth_gain"],
            "growth_max": growth_best["growth_gain"],
            "change_pct_vs_compromise": (growth_best["growth_gain"] / max(compromise["growth_gain"], 1e-9) - 1.0) * 100,
            "interpretation": "Tăng trưởng tăng thêm khi chọn nghiệm tăng trưởng tối đa",
        },
        {
            "metric": "inclusion_loss_region_gini",
            "compromise": compromise["region_gini"],
            "growth_max": growth_best["region_gini"],
            "change_pct_vs_compromise": (growth_best["region_gini"] / max(compromise["region_gini"], 1e-9) - 1.0) * 100,
            "interpretation": "Mất mát bao trùm: Gini vùng cao hơn là xấu hơn",
        },
        {
            "metric": "environment_loss_emission",
            "compromise": compromise["emission_index"],
            "growth_max": growth_best["emission_index"],
            "change_pct_vs_compromise": (growth_best["emission_index"] / max(compromise["emission_index"], 1e-9) - 1.0) * 100,
            "interpretation": "Mất mát môi trường: phát thải cao hơn là xấu hơn",
        },
    ]
    return pd.DataFrame(rows)


def _random_allocations(n: int, budget: float, floor: float, cap: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    accepted = []
    extra_budget = budget - floor * len(REGION_CODES)
    while len(accepted) < n:
        extra = rng.dirichlet(np.ones(len(REGION_CODES))) * extra_budget
        region_totals = floor + extra
        if np.any(region_totals > cap):
            continue
        item_shares = rng.dirichlet(np.array([1.1, 1.1, 1.0, 1.25]), size=len(REGION_CODES))
        accepted.append(_repair_allocation_24((region_totals[:, None] * item_shares).reshape(-1), budget=budget, floor=floor, cap=cap))
    return np.stack(accepted)


def pareto_frontier(
    samples: int = 700,
    budget: float = 50000.0,
    floor: float = 5000.0,
    cap: float = 12000.0,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fallback random feasible Pareto approximation for smoke tests."""

    allocations = _random_allocations(samples, budget, floor, cap, seed)
    e = PARETO_ENVIRONMENT["emission"]
    rho = PARETO_ENVIRONMENT["cyber_risk"]
    sig = PARETO_ENVIRONMENT["risk_reduction"]
    rows = []
    for idx, x in enumerate(allocations):
        region_totals = x.sum(axis=1)
        rows.append(
            {
                "solution": idx,
                "growth_gain": float((BETA_MATRIX * x).sum()),
                "region_gini": gini(region_totals),
                "emission_index": float((e * (x[:, ITEMS.index("I")] + x[:, ITEMS.index("AI")])).sum()),
                "cyber_risk_index": float((rho * x[:, ITEMS.index("AI")]).sum() - (sig * x[:, ITEMS.index("H")]).sum()),
                "method": "random feasible fallback",
                "n_variables": 24,
                "n_generations": 0,
                "population_size": samples,
            }
        )
    df = pd.DataFrame(rows)
    objective = np.column_stack([-df["growth_gain"], df["region_gini"], df["emission_index"], df["cyber_risk_index"]])
    dominated = np.zeros(len(df), dtype=bool)
    for i in range(len(df)):
        better_or_equal = np.all(objective <= objective[i], axis=1)
        strictly_better = np.any(objective < objective[i], axis=1)
        dominated[i] = bool(np.any(better_or_equal & strictly_better))
    pareto = _pareto_topsis(df.loc[~dominated].copy())
    return df, pareto


def _solve_stochastic_linprog(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    beta_first: np.ndarray | None = None,
    beta_second: np.ndarray | None = None,
    probabilities: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, float, bool, str]:
    scenario_keys = list(STOCHASTIC_SCENARIOS)
    n_j = len(ITEMS)
    n_s = len(scenario_keys)
    beta_first = STOCHASTIC_BETA_BASE if beta_first is None else beta_first
    beta_second = STOCHASTIC_BETA_SCENARIO if beta_second is None else beta_second
    probabilities = np.array([STOCHASTIC_SCENARIOS[k]["prob"] for k in scenario_keys]) if probabilities is None else probabilities
    n_var = n_j + n_s * n_j
    c = np.zeros(n_var)
    c[:n_j] = -beta_first
    for s_idx in range(n_s):
        c[n_j + s_idx * n_j : n_j + (s_idx + 1) * n_j] = -probabilities[s_idx] * beta_second[s_idx]
    a_ub = []
    b_ub = []
    row = np.zeros(n_var)
    row[:n_j] = 1.0
    a_ub.append(row)
    b_ub.append(first_budget)
    for s_idx in range(n_s):
        start = n_j + s_idx * n_j
        row = np.zeros(n_var)
        row[start : start + n_j] = 1.0
        a_ub.append(row)
        b_ub.append(recourse_budget)
        row = np.zeros(n_var)
        row[start + ITEMS.index("AI")] = 1.0
        row[ITEMS.index("H")] = -0.5
        a_ub.append(row)
        b_ub.append(0.0)
    res = linprog(c, A_ub=np.vstack(a_ub), b_ub=np.array(b_ub), bounds=[(0, None)] * n_var, method="highs")
    if not res.success:
        return np.zeros(n_j), np.zeros((n_s, n_j)), 0.0, False, res.message
    return res.x[:n_j], res.x[n_j:].reshape(n_s, n_j), float(-res.fun), True, res.message


def solve_stochastic_program_pyomo(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float | bool | str]]:
    """Solve exercise 10 with Pyomo, preferring CBC/GLPK as stated in the brief."""

    scenario_keys = list(STOCHASTIC_SCENARIOS)
    model = pyo.ConcreteModel()
    model.J = pyo.Set(initialize=ITEMS)
    model.S = pyo.Set(initialize=scenario_keys)
    p = {s: STOCHASTIC_SCENARIOS[s]["prob"] for s in scenario_keys}
    beta = dict(zip(ITEMS, STOCHASTIC_BETA_BASE))
    beta_s = {(s, item): STOCHASTIC_BETA_SCENARIO[i, j] for i, s in enumerate(scenario_keys) for j, item in enumerate(ITEMS)}
    model.p = pyo.Param(model.S, initialize=p)
    model.beta = pyo.Param(model.J, initialize=beta)
    model.beta_s = pyo.Param(model.S, model.J, initialize=beta_s)
    model.x = pyo.Var(model.J, within=pyo.NonNegativeReals)
    model.y = pyo.Var(model.S, model.J, within=pyo.NonNegativeReals)
    model.budget1 = pyo.Constraint(expr=sum(model.x[j] for j in model.J) <= float(first_budget))
    model.budget2 = pyo.Constraint(model.S, rule=lambda m, s: sum(m.y[s, j] for j in m.J) <= float(recourse_budget))
    model.ai_capacity = pyo.Constraint(model.S, rule=lambda m, s: m.y[s, "AI"] <= 0.5 * m.x["H"])
    model.obj = pyo.Objective(
        expr=sum(model.beta[j] * model.x[j] for j in model.J)
        + sum(model.p[s] * sum(model.beta_s[s, j] * model.y[s, j] for j in model.J) for s in model.S),
        sense=pyo.maximize,
    )
    solver_name = ""
    try:
        errors = []
        result = None
        for candidate in ("cbc", "glpk", "appsi_highs"):
            try:
                solver = pyo.SolverFactory(candidate)
                if candidate != "appsi_highs" and not solver.available(exception_flag=False):
                    errors.append(f"{candidate}: not available")
                    continue
                result = solver.solve(model)
                status = str(result.solver.termination_condition)
                if "optimal" not in status.lower():
                    errors.append(f"{candidate}: {status}")
                    continue
                solver_name = candidate
                break
            except Exception as exc:
                errors.append(f"{candidate}: {exc}")
        if not solver_name:
            raise RuntimeError("; ".join(errors))
        x = np.array([pyo.value(model.x[j]) for j in ITEMS], dtype=float)
        y = np.array([[pyo.value(model.y[s, j]) for j in ITEMS] for s in scenario_keys], dtype=float)
        objective = float(pyo.value(model.obj))
        success = True
    except Exception as exc:
        if os.getenv("AIDEOM_STRICT_SOLVERS") == "1":
            raise
        x, y, objective, success, status = _solve_stochastic_linprog(first_budget=first_budget, recourse_budget=recourse_budget)
        status = f"Pyomo fallback to SciPy: {exc}" if success else str(exc)

    first_stage = pd.DataFrame({"item": ITEMS, "item_label": [ITEM_LABELS[i] for i in ITEMS], "first_stage_budget": x, "base_beta": STOCHASTIC_BETA_BASE})
    recourse_rows = []
    for s_idx, s in enumerate(scenario_keys):
        for j, item in enumerate(ITEMS):
            recourse_rows.append(
                {
                    "scenario": s,
                    "scenario_name": STOCHASTIC_SCENARIOS[s]["name"],
                    "probability": STOCHASTIC_SCENARIOS[s]["prob"],
                    "item": item,
                    "item_label": ITEM_LABELS[item],
                    "recourse_budget": y[s_idx, j],
                    "scenario_beta": STOCHASTIC_BETA_SCENARIO[s_idx, j],
                }
            )
    perfect = expected_value_perfect_information(first_budget=first_budget, recourse_budget=recourse_budget)
    deterministic_value = expected_value_solution(first_budget=first_budget, recourse_budget=recourse_budget)["objective_under_uncertainty"]
    summary = {
        "success": bool(success),
        "status": status,
        "solver": solver_name or "SciPy HiGHS fallback",
        "objective": objective,
        "expected_perfect_information_value": perfect,
        "EVPI": max(0.0, perfect - objective),
        "VSS": max(0.0, objective - deterministic_value),
    }
    return first_stage, pd.DataFrame(recourse_rows), summary


def solve_stochastic_program(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float | bool | str]]:
    """Backward-compatible alias using Pyomo first and SciPy as fallback."""

    return solve_stochastic_program_pyomo(first_budget=first_budget, recourse_budget=recourse_budget)


def deterministic_scenario_solutions() -> pd.DataFrame:
    """Solve a deterministic version for each individual scenario."""

    rows = []
    for idx, (key, scenario) in enumerate(STOCHASTIC_SCENARIOS.items()):
        beta_second = np.tile(STOCHASTIC_BETA_SCENARIO[idx], (len(STOCHASTIC_SCENARIOS), 1))
        probs = np.zeros(len(STOCHASTIC_SCENARIOS))
        probs[idx] = 1.0
        x, y, objective, success, status = _solve_stochastic_linprog(beta_second=beta_second, probabilities=probs)
        rows.append(
            {
                "scenario": key,
                "scenario_name": scenario["name"],
                "success": success,
                "status": status,
                "objective": objective,
                "x_I": x[0],
                "x_D": x[1],
                "x_AI": x[2],
                "x_H": x[3],
                "recourse_best_item": ITEMS[int(np.argmax(y[idx]))] if success else "",
            }
        )
    return pd.DataFrame(rows)


def expected_value_solution(first_budget: float = 65000.0, recourse_budget: float = 15000.0) -> dict[str, float]:
    """Solve the expected-value deterministic problem and evaluate it under uncertainty."""

    expected_beta = np.average(
        STOCHASTIC_BETA_SCENARIO,
        axis=0,
        weights=[STOCHASTIC_SCENARIOS[k]["prob"] for k in STOCHASTIC_SCENARIOS],
    )
    beta_second = np.tile(expected_beta, (len(STOCHASTIC_SCENARIOS), 1))
    x, y, objective, success, _ = _solve_stochastic_linprog(first_budget=first_budget, recourse_budget=recourse_budget, beta_second=beta_second)
    first_value = float(STOCHASTIC_BETA_BASE @ x)
    second_value = 0.0
    for s_idx, key in enumerate(STOCHASTIC_SCENARIOS):
        second_value += STOCHASTIC_SCENARIOS[key]["prob"] * float(STOCHASTIC_BETA_SCENARIO[s_idx] @ y[s_idx])
    return {"success": float(success), "expected_value_objective": objective, "objective_under_uncertainty": first_value + second_value}


def expected_value_perfect_information(first_budget: float = 65000.0, recourse_budget: float = 15000.0) -> float:
    """Expected objective if the scenario were known before choosing recourse."""

    value = 0.0
    for idx, key in enumerate(STOCHASTIC_SCENARIOS):
        value += STOCHASTIC_SCENARIOS[key]["prob"] * (first_budget * STOCHASTIC_BETA_BASE.max() + recourse_budget * STOCHASTIC_BETA_SCENARIO[idx].max())
    return float(value)


def robust_regret_solution(grid_step: float = 5000.0) -> pd.DataFrame:
    """Small robust-regret search over first-stage allocations."""

    scenario_best = deterministic_scenario_solutions().set_index("scenario")["objective"].to_dict()
    rows = []
    values = np.arange(0, 65000 + 1e-9, grid_step)
    for x_i in values:
        for x_d in values:
            for x_ai in values:
                x_h = 65000 - x_i - x_d - x_ai
                if x_h < 0:
                    continue
                x = np.array([x_i, x_d, x_ai, x_h], dtype=float)
                regrets = []
                for s_idx, key in enumerate(STOCHASTIC_SCENARIOS):
                    # best recourse item is constrained by y_AI <= 0.5*x_H
                    y_budget = 15000.0
                    y = np.zeros(len(ITEMS))
                    if STOCHASTIC_BETA_SCENARIO[s_idx, ITEMS.index("AI")] == STOCHASTIC_BETA_SCENARIO[s_idx].max():
                        y_ai = min(y_budget, 0.5 * x[ITEMS.index("H")])
                        y[ITEMS.index("AI")] = y_ai
                        remaining = y_budget - y_ai
                        if remaining > 0:
                            best_non_ai = int(np.argmax(np.where(np.arange(len(ITEMS)) == ITEMS.index("AI"), -np.inf, STOCHASTIC_BETA_SCENARIO[s_idx])))
                            y[best_non_ai] = remaining
                    else:
                        y[int(np.argmax(STOCHASTIC_BETA_SCENARIO[s_idx]))] = y_budget
                    scenario_value = float(STOCHASTIC_BETA_BASE @ x + STOCHASTIC_BETA_SCENARIO[s_idx] @ y)
                    regrets.append(max(0.0, scenario_best[key] - scenario_value))
                rows.append({"x_I": x_i, "x_D": x_d, "x_AI": x_ai, "x_H": x_h, "max_regret": max(regrets), "mean_regret": float(np.mean(regrets))})
    return pd.DataFrame(rows).sort_values("max_regret").reset_index(drop=True)

