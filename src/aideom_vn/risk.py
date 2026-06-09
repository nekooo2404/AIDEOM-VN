"""Risk, Pareto/NSGA-II and stochastic-programming models."""

from __future__ import annotations

import os
import warnings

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


def _digital_fairness_shortfall(matrix: np.ndarray, gamma: float = 0.002, fairness_lambda: float = 0.70) -> tuple[np.ndarray, float, np.ndarray]:
    """Return C5 digital-index values, threshold and positive violations."""

    d0 = np.array([38, 78, 55, 32, 82, 48], dtype=float)
    digital_after = d0 + gamma * matrix[:, ITEMS.index("D")]
    threshold = float(fairness_lambda * digital_after.max())
    shortfall = np.maximum(0.0, threshold - digital_after)
    return digital_after, threshold, shortfall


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


def _repair_allocation_24(
    raw: np.ndarray,
    budget: float = 50000.0,
    floor: float = 5000.0,
    cap: float = 12000.0,
    min_h: float = 12000.0,
    gamma: float = 0.002,
    fairness_lambda: float = 0.70,
) -> np.ndarray:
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
    d_idx = ITEMS.index("D")
    for _ in range(10):
        _digital_after, _threshold, shortfall = _digital_fairness_shortfall(allocation, gamma=gamma, fairness_lambda=fairness_lambda)
        if shortfall.max() <= 1e-7:
            break
        h_surplus = max(0.0, allocation[:, h_idx].sum() - min_h)
        for r in np.argsort(-shortfall):
            needed = shortfall[r] / max(gamma, 1e-12)
            if needed <= 1e-9:
                continue
            donors = [j for j in range(n_items) if j != d_idx and (j != h_idx or h_surplus > 1e-9)]
            if not donors:
                continue
            available_by_item = allocation[r, donors].copy()
            if h_idx in donors:
                h_pos = donors.index(h_idx)
                available_by_item[h_pos] = min(available_by_item[h_pos], h_surplus)
            available = float(available_by_item.sum())
            if available <= 1e-9:
                continue
            shift = min(needed, available)
            allocation[r, donors] -= shift * available_by_item / available
            allocation[r, d_idx] += shift
            if h_idx in donors:
                h_surplus = max(0.0, allocation[:, h_idx].sum() - min_h)
            needed -= shift
            if needed <= 1e-9:
                continue
            region_totals = allocation.sum(axis=1)
            capacity = max(0.0, cap - region_totals[r])
            if capacity <= 1e-9:
                continue
            for donor in np.argsort(-_digital_after):
                if donor == r or needed <= 1e-9 or capacity <= 1e-9:
                    continue
                donor_total_surplus = max(0.0, region_totals[donor] - floor)
                if donor_total_surplus <= 1e-9:
                    continue
                donor_items = [j for j in range(n_items) if j != h_idx]
                available_by_item = allocation[donor, donor_items].copy()
                if h_surplus > 1e-9:
                    donor_items.append(h_idx)
                    available_by_item = np.append(available_by_item, min(allocation[donor, h_idx], h_surplus))
                available = float(available_by_item.sum())
                if available <= 1e-9:
                    continue
                move = min(needed, capacity, donor_total_surplus, available)
                allocation[donor, donor_items] -= move * available_by_item / available
                allocation[r, d_idx] += move
                region_totals[donor] -= move
                region_totals[r] += move
                capacity -= move
                needed -= move
                if h_idx in donor_items:
                    h_surplus = max(0.0, allocation[:, h_idx].sum() - min_h)
    return allocation


def _nsga_constraints(
    matrix: np.ndarray,
    budget: float = 50000.0,
    floor: float = 5000.0,
    cap: float = 12000.0,
    min_h: float = 12000.0,
    gamma: float = 0.002,
    fairness_lambda: float = 0.70,
) -> np.ndarray:
    """C1-C6 constraints from exercise 4 reused by exercise 7."""

    region_totals = matrix.sum(axis=1)
    _digital_after, _threshold, c5_shortfall = _digital_fairness_shortfall(matrix, gamma=gamma, fairness_lambda=fairness_lambda)
    return np.r_[
        matrix.sum() - budget,
        floor - region_totals,
        region_totals - cap,
        min_h - matrix[:, ITEMS.index("H")].sum(),
        c5_shortfall,
        -matrix.reshape(-1),
    ].astype(float)


def _nsga_soft_constraints(
    matrix: np.ndarray,
    budget: float = 50000.0,
    floor: float = 5000.0,
    cap: float = 12000.0,
    min_h: float = 12000.0,
) -> np.ndarray:
    """C1-C4 and C6 constraints used when hard C5 is infeasible."""

    region_totals = matrix.sum(axis=1)
    return np.r_[
        matrix.sum() - budget,
        floor - region_totals,
        region_totals - cap,
        min_h - matrix[:, ITEMS.index("H")].sum(),
        -matrix.reshape(-1),
    ].astype(float)


def _allocation_objective_metrics(matrix: np.ndarray, c5_penalty_weight: float = 0.0) -> dict[str, float | bool]:
    region_totals = matrix.sum(axis=1)
    digital_after, fairness_threshold, fairness_shortfall = _digital_fairness_shortfall(matrix)
    env = PARETO_ENVIRONMENT
    growth = float((BETA_MATRIX * matrix).sum())
    region_gini = gini(region_totals)
    emission = float((env["emission"] * (matrix[:, ITEMS.index("I")] + matrix[:, ITEMS.index("AI")])).sum())
    cyber = float((env["cyber_risk"] * matrix[:, ITEMS.index("AI")]).sum() - (env["risk_reduction"] * matrix[:, ITEMS.index("H")]).sum())
    c5_shortfall = float(fairness_shortfall.sum())
    c5_max = float(fairness_shortfall.max())
    return {
        "growth_gain": growth,
        "region_gini": region_gini,
        "inclusion_objective": region_gini + c5_penalty_weight * c5_shortfall / 100.0,
        "emission_index": emission,
        "cyber_risk_index": cyber,
        "fairness_threshold": float(fairness_threshold),
        "fairness_shortfall": c5_shortfall,
        "c5_max_violation": c5_max,
        "c5_feasible": bool(c5_max <= 1e-6),
    }


def _pareto_tables_from_allocations(
    X: np.ndarray,
    method: str,
    n_gen: int,
    pop_size: int,
    c5_mode: str,
    c5_penalty_weight: float = 0.0,
    solver_warning: str = "",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows = []
    allocation_rows = []
    for idx, x in enumerate(np.asarray(X, dtype=float)):
        matrix = _repair_allocation_24(x)
        metrics = _allocation_objective_metrics(matrix, c5_penalty_weight=c5_penalty_weight)
        row = {
            "solution": idx,
            **metrics,
            "method": method,
            "c5_mode": c5_mode,
            "n_variables": 24,
            "n_generations": n_gen,
            "population_size": pop_size,
        }
        if solver_warning:
            row["solver_warning"] = solver_warning
        rows.append(row)
        digital_after, _fairness_threshold, fairness_shortfall = _digital_fairness_shortfall(matrix)
        for r, region in enumerate(REGION_CODES):
            for j, item in enumerate(ITEMS):
                allocation_rows.append(
                    {
                        "solution": idx,
                        "region_code": region,
                        "item": item,
                        "item_label": ITEM_LABELS[item],
                        "amount": float(matrix[r, j]),
                        "digital_after": float(digital_after[r]),
                        "c5_shortfall": float(fairness_shortfall[r]),
                    }
                )
    all_solutions = pd.DataFrame(rows)
    pareto = _pareto_topsis(all_solutions.copy()) if not all_solutions.empty else all_solutions
    return all_solutions, pareto, pd.DataFrame(allocation_rows)


def _make_nsga_problem(
    elementwise_problem_class,
    budget: float = 50000.0,
    floor: float = 5000.0,
    cap: float = 12000.0,
    soft_c5: bool = False,
    c5_penalty_weight: float = 1.0,
):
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
                n_ieq_constr=38 if soft_c5 else 44,
                xl=np.zeros(len(REGION_CODES) * len(ITEMS)),
                xu=np.ones(len(REGION_CODES) * len(ITEMS)) * cap,
            )

        def _evaluate(self, x: np.ndarray, out: dict, *args, **kwargs) -> None:
            X = _repair_allocation_24(np.asarray(x, dtype=float), budget=self.budget, floor=self.floor, cap=self.cap)
            metrics = _allocation_objective_metrics(X, c5_penalty_weight=c5_penalty_weight if soft_c5 else 0.0)
            out["F"] = np.array(
                [
                    -float(metrics["growth_gain"]),
                    float(metrics["inclusion_objective"]),
                    float(metrics["emission_index"]),
                    float(metrics["cyber_risk_index"]),
                ],
                dtype=float,
            )
            if soft_c5:
                out["G"] = _nsga_soft_constraints(X, budget=self.budget, floor=self.floor, cap=self.cap)
            else:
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

        def run_nsga(soft_c5: bool):
            problem = _make_nsga_problem(ElementwiseProblem, soft_c5=soft_c5, c5_penalty_weight=1.0)
            algorithm = NSGA2(pop_size=pop_size, sampling=FeasibleAllocationSampling(), repair=FeasibleAllocationRepair())
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    message="divide by zero encountered in power",
                    category=RuntimeWarning,
                    module=r"pymoo\.operators\.crossover\.sbx",
                )
                return minimize(problem, algorithm, ("n_gen", n_gen), seed=seed, verbose=False)

        res = run_nsga(soft_c5=False)
        warning = ""
        method = "pymoo NSGA-II"
        c5_mode = "C1-C6 hard"
        if res.X is None or res.F is None or np.asarray(res.X).ndim == 0:
            warning = "Hard C5 is infeasible with the current exercise data; switched to NSGA-II with soft C5 penalty."
            res = run_nsga(soft_c5=True)
            method = "pymoo NSGA-II soft-C5"
            c5_mode = "C1-C4,C6 hard + C5 penalized"
        if res.X is None or res.F is None or np.asarray(res.X).ndim == 0:
            raise RuntimeError("pymoo returned no nondominated solutions after hard and soft C5 attempts")
        X = np.asarray(res.X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        return _pareto_tables_from_allocations(
            X,
            method=method,
            n_gen=n_gen,
            pop_size=pop_size,
            c5_mode=c5_mode,
            c5_penalty_weight=1.0 if "soft" in method else 0.0,
            solver_warning=warning,
        )
    except Exception as exc:
        if os.getenv("AIDEOM_STRICT_SOLVERS") == "1":
            raise
        all_solutions, pareto = pareto_frontier(samples=700, seed=seed)
        all_solutions["method"] = "random repaired fallback"
        all_solutions["solver_warning"] = f"pymoo unavailable or failed: {exc}"
        pareto["method"] = "random repaired fallback"
        pareto["solver_warning"] = f"pymoo unavailable or failed: {exc}"
        return all_solutions, pareto, pd.DataFrame()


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
                "fairness_shortfall": float(_digital_fairness_shortfall(x)[2].sum()),
                "c5_max_violation": float(_digital_fairness_shortfall(x)[2].max()),
                "c5_feasible": bool(_digital_fairness_shortfall(x)[2].max() <= 1e-6),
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
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
    beta_first: np.ndarray | None = None,
    beta_second: np.ndarray | None = None,
    probabilities: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, bool, str]:
    scenario_keys = list(STOCHASTIC_SCENARIOS)
    n_j = len(ITEMS)
    n_s = len(scenario_keys)
    reserve_per_item = recourse_budget / n_j if reserve_per_item is None else reserve_per_item
    beta_first = STOCHASTIC_BETA_BASE if beta_first is None else beta_first
    beta_second = STOCHASTIC_BETA_SCENARIO if beta_second is None else beta_second
    probabilities = np.array([STOCHASTIC_SCENARIOS[k]["prob"] for k in scenario_keys]) if probabilities is None else probabilities
    y_start = n_j
    over_start = n_j + n_s * n_j
    n_var = n_j + 2 * n_s * n_j
    c = np.zeros(n_var)
    c[:n_j] = -beta_first
    for s_idx in range(n_s):
        c[y_start + s_idx * n_j : y_start + (s_idx + 1) * n_j] = -probabilities[s_idx] * beta_second[s_idx]
        c[over_start + s_idx * n_j : over_start + (s_idx + 1) * n_j] = probabilities[s_idx] * penalty_rate
    a_ub = []
    b_ub = []
    row = np.zeros(n_var)
    row[:n_j] = 1.0
    a_ub.append(row)
    b_ub.append(first_budget)
    for s_idx in range(n_s):
        start = y_start + s_idx * n_j
        over = over_start + s_idx * n_j
        row = np.zeros(n_var)
        row[start : start + n_j] = 1.0
        a_ub.append(row)
        b_ub.append(recourse_budget)
        row = np.zeros(n_var)
        row[start + ITEMS.index("AI")] = 1.0
        row[ITEMS.index("H")] = -0.5
        a_ub.append(row)
        b_ub.append(0.0)
        for j in range(n_j):
            row = np.zeros(n_var)
            row[start + j] = 1.0
            row[over + j] = -1.0
            a_ub.append(row)
            b_ub.append(float(reserve_per_item))
    res = linprog(c, A_ub=np.vstack(a_ub), b_ub=np.array(b_ub), bounds=[(0, None)] * n_var, method="highs")
    if not res.success:
        return np.zeros(n_j), np.zeros((n_s, n_j)), np.zeros((n_s, n_j)), 0.0, False, res.message
    y = res.x[y_start:over_start].reshape(n_s, n_j)
    over = res.x[over_start:].reshape(n_s, n_j)
    return res.x[:n_j], y, over, float(-res.fun), True, res.message


def solve_stochastic_program_pyomo(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float | bool | str]]:
    """Solve exercise 10 with Pyomo, preferring CBC/GLPK as stated in the brief."""

    scenario_keys = list(STOCHASTIC_SCENARIOS)
    reserve_per_item = recourse_budget / len(ITEMS) if reserve_per_item is None else reserve_per_item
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
    model.over_reserve = pyo.Var(model.S, model.J, within=pyo.NonNegativeReals)
    model.budget1 = pyo.Constraint(expr=sum(model.x[j] for j in model.J) <= float(first_budget))
    model.budget2 = pyo.Constraint(model.S, rule=lambda m, s: sum(m.y[s, j] for j in m.J) <= float(recourse_budget))
    model.ai_capacity = pyo.Constraint(model.S, rule=lambda m, s: m.y[s, "AI"] <= 0.5 * m.x["H"])
    model.reserve_excess = pyo.Constraint(model.S, model.J, rule=lambda m, s, j: m.over_reserve[s, j] >= m.y[s, j] - float(reserve_per_item))
    model.obj = pyo.Objective(
        expr=sum(model.beta[j] * model.x[j] for j in model.J)
        + sum(
            model.p[s]
            * sum(model.beta_s[s, j] * model.y[s, j] - float(penalty_rate) * model.over_reserve[s, j] for j in model.J)
            for s in model.S
        ),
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
        over = np.array([[pyo.value(model.over_reserve[s, j]) for j in ITEMS] for s in scenario_keys], dtype=float)
        objective = float(pyo.value(model.obj))
        success = True
    except Exception as exc:
        if os.getenv("AIDEOM_STRICT_SOLVERS") == "1":
            raise
        x, y, over, objective, success, status = _solve_stochastic_linprog(
            first_budget=first_budget,
            recourse_budget=recourse_budget,
            penalty_rate=penalty_rate,
            reserve_per_item=reserve_per_item,
        )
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
                    "reserve_per_item": float(reserve_per_item),
                    "over_reserve": over[s_idx, j],
                    "penalty_cost": float(penalty_rate * over[s_idx, j]),
                    "scenario_beta": STOCHASTIC_BETA_SCENARIO[s_idx, j],
                }
            )
    perfect = expected_value_perfect_information(
        first_budget=first_budget,
        recourse_budget=recourse_budget,
        penalty_rate=penalty_rate,
        reserve_per_item=reserve_per_item,
    )
    deterministic_value = expected_value_solution(
        first_budget=first_budget,
        recourse_budget=recourse_budget,
        penalty_rate=penalty_rate,
        reserve_per_item=reserve_per_item,
    )["objective_under_uncertainty"]
    summary = {
        "success": bool(success),
        "status": status,
        "solver": solver_name or "SciPy HiGHS fallback",
        "objective": objective,
        "penalty_rate": float(penalty_rate),
        "reserve_per_item": float(reserve_per_item),
        "expected_penalty_cost": float(
            sum(
                STOCHASTIC_SCENARIOS[s]["prob"] * float(penalty_rate) * float(over[s_idx].sum())
                for s_idx, s in enumerate(scenario_keys)
            )
        ),
        "expected_perfect_information_value": perfect,
        "EVPI": max(0.0, perfect - objective),
        "VSS": max(0.0, objective - deterministic_value),
    }
    return first_stage, pd.DataFrame(recourse_rows), summary


def solve_stochastic_program(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float | bool | str]]:
    """Backward-compatible alias using Pyomo first and SciPy as fallback."""

    return solve_stochastic_program_pyomo(
        first_budget=first_budget,
        recourse_budget=recourse_budget,
        penalty_rate=penalty_rate,
        reserve_per_item=reserve_per_item,
    )


def deterministic_scenario_solutions(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
) -> pd.DataFrame:
    """Solve a deterministic version for each individual scenario."""

    rows = []
    reserve_per_item = recourse_budget / len(ITEMS) if reserve_per_item is None else reserve_per_item
    for idx, (key, scenario) in enumerate(STOCHASTIC_SCENARIOS.items()):
        beta_second = np.tile(STOCHASTIC_BETA_SCENARIO[idx], (len(STOCHASTIC_SCENARIOS), 1))
        probs = np.zeros(len(STOCHASTIC_SCENARIOS))
        probs[idx] = 1.0
        x, y, over, objective, success, status = _solve_stochastic_linprog(
            first_budget=first_budget,
            recourse_budget=recourse_budget,
            penalty_rate=penalty_rate,
            reserve_per_item=reserve_per_item,
            beta_second=beta_second,
            probabilities=probs,
        )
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
                "penalty_cost": float(penalty_rate * over[idx].sum()) if success else 0.0,
                "recourse_best_item": ITEMS[int(np.argmax(y[idx]))] if success else "",
            }
        )
    return pd.DataFrame(rows)


def expected_value_solution(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
) -> dict[str, float]:
    """Solve the expected-value deterministic problem and evaluate it under uncertainty."""

    reserve_per_item = recourse_budget / len(ITEMS) if reserve_per_item is None else reserve_per_item
    expected_beta = np.average(
        STOCHASTIC_BETA_SCENARIO,
        axis=0,
        weights=[STOCHASTIC_SCENARIOS[k]["prob"] for k in STOCHASTIC_SCENARIOS],
    )
    beta_second = np.tile(expected_beta, (len(STOCHASTIC_SCENARIOS), 1))
    x, y, over, objective, success, _ = _solve_stochastic_linprog(
        first_budget=first_budget,
        recourse_budget=recourse_budget,
        penalty_rate=penalty_rate,
        reserve_per_item=reserve_per_item,
        beta_second=beta_second,
    )
    first_value = float(STOCHASTIC_BETA_BASE @ x)
    second_value = 0.0
    for s_idx, key in enumerate(STOCHASTIC_SCENARIOS):
        second_value += STOCHASTIC_SCENARIOS[key]["prob"] * float(
            STOCHASTIC_BETA_SCENARIO[s_idx] @ y[s_idx] - penalty_rate * over[s_idx].sum()
        )
    return {"success": float(success), "expected_value_objective": objective, "objective_under_uncertainty": first_value + second_value}


def expected_value_perfect_information(
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
) -> float:
    """Expected objective if the scenario were known before choosing recourse."""

    value = 0.0
    reserve_per_item = recourse_budget / len(ITEMS) if reserve_per_item is None else reserve_per_item
    for idx, key in enumerate(STOCHASTIC_SCENARIOS):
        beta_second = np.tile(STOCHASTIC_BETA_SCENARIO[idx], (len(STOCHASTIC_SCENARIOS), 1))
        probs = np.zeros(len(STOCHASTIC_SCENARIOS))
        probs[idx] = 1.0
        _x, _y, _over, objective, success, _status = _solve_stochastic_linprog(
            first_budget=first_budget,
            recourse_budget=recourse_budget,
            penalty_rate=penalty_rate,
            reserve_per_item=reserve_per_item,
            beta_second=beta_second,
            probabilities=probs,
        )
        if success:
            value += STOCHASTIC_SCENARIOS[key]["prob"] * objective
    return float(value)


def robust_regret_solution(
    grid_step: float = 5000.0,
    first_budget: float = 65000.0,
    recourse_budget: float = 15000.0,
    penalty_rate: float = 0.15,
    reserve_per_item: float | None = None,
) -> pd.DataFrame:
    """Small robust-regret search over first-stage allocations."""

    reserve_per_item = recourse_budget / len(ITEMS) if reserve_per_item is None else reserve_per_item
    scenario_best = deterministic_scenario_solutions(
        first_budget=first_budget,
        recourse_budget=recourse_budget,
        penalty_rate=penalty_rate,
        reserve_per_item=reserve_per_item,
    ).set_index("scenario")["objective"].to_dict()
    rows = []
    values = np.arange(0, first_budget + 1e-9, grid_step)
    for x_i in values:
        for x_d in values:
            for x_ai in values:
                x_h = first_budget - x_i - x_d - x_ai
                if x_h < 0:
                    continue
                x = np.array([x_i, x_d, x_ai, x_h], dtype=float)
                regrets = []
                for s_idx, key in enumerate(STOCHASTIC_SCENARIOS):
                    # best recourse item is constrained by y_AI <= 0.5*x_H
                    y_budget = recourse_budget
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
                    over = np.maximum(0.0, y - reserve_per_item)
                    scenario_value = float(STOCHASTIC_BETA_BASE @ x + STOCHASTIC_BETA_SCENARIO[s_idx] @ y - penalty_rate * over.sum())
                    regrets.append(max(0.0, scenario_best[key] - scenario_value))
                rows.append({"x_I": x_i, "x_D": x_d, "x_AI": x_ai, "x_H": x_h, "max_regret": max(regrets), "mean_regret": float(np.mean(regrets))})
    return pd.DataFrame(rows).sort_values("max_regret").reset_index(drop=True)

