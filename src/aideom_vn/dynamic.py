"""Exercise 8: dynamic policy-path simulation for 2026-2035."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .constants import PRODUCTION_COEFFICIENTS
from .production import estimate_tfp


DYNAMIC_PARAMS = {
    "delta_K": 0.05,
    "delta_D": 0.12,
    "delta_AI": 0.15,
    "theta_H": 0.80,
    "mu": 0.02,
    "phi1": 0.003,
    "phi2": 0.002,
    "phi3": 0.004,
    "investment_unit": 1000.0,
}


def _cobb_douglas(A: float, K: float, L: float, D: float, AI: float, H: float) -> float:
    c = PRODUCTION_COEFFICIENTS
    return float(A * K ** c["K"] * L ** c["L"] * D ** c["D"] * AI ** c["AI"] * H ** c["H"])


def _dynamic_transition(
    K: float,
    D: float,
    AI: float,
    H: float,
    A: float,
    I_K: float,
    I_D: float,
    I_AI: float,
    I_H: float,
) -> tuple[float, float, float, float, float]:
    """State equations from exercise 8 with investments expressed in nghìn tỷ VND."""

    unit = DYNAMIC_PARAMS["investment_unit"]
    i_k = I_K / unit
    i_d = I_D / unit
    i_ai = I_AI / unit
    i_h = I_H / unit
    next_K = (1 - DYNAMIC_PARAMS["delta_K"]) * K + I_K
    next_D = (1 - DYNAMIC_PARAMS["delta_D"]) * D + i_d
    next_AI = (1 - DYNAMIC_PARAMS["delta_AI"]) * AI + i_ai
    brain_drain = DYNAMIC_PARAMS["mu"] * H
    next_H = H + DYNAMIC_PARAMS["theta_H"] * i_h - brain_drain
    next_D = min(60.0, max(1.0, next_D))
    next_AI = min(240.0, max(1.0, next_AI))
    next_H = min(65.0, max(1.0, next_H))
    next_A = A * (
        1
        + DYNAMIC_PARAMS["phi1"] * (next_D / 100.0)
        + DYNAMIC_PARAMS["phi2"] * (next_AI / 100.0)
        + DYNAMIC_PARAMS["phi3"] * (next_H / 100.0)
    )
    return next_K, next_D, next_AI, next_H, next_A


def simulate_dynamic_strategy(
    macro: pd.DataFrame,
    strategy: str = "balanced",
    start_year: int = 2026,
    end_year: int = 2035,
    shock_2028: bool = False,
    rho: float = 0.97,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Simulate dynamic investment paths and discounted welfare.

    This implements the spirit of exercise 8 with transparent state dynamics.
    It is deterministic and fast enough for Streamlit interaction.
    """

    tfp = estimate_tfp(macro)
    a0 = float(tfp["TFP_A"].iloc[-1])
    K = 27500.0
    L = 53.9
    D = 20.3
    AI = 86.0
    H = 30.0
    A = a0 * 1.012
    years = list(range(start_year, end_year + 1))
    rows = []
    welfare = 0.0

    for idx, year in enumerate(years):
        base_y = _cobb_douglas(A, K, L, D, AI, H)
        if shock_2028 and year == 2028:
            base_y *= 0.92

        if strategy == "front_load":
            invest_rate = max(0.16, 0.30 - 0.018 * idx)
            shares = np.array([0.30, 0.28, 0.24, 0.18], dtype=float)
        elif strategy == "human_first":
            invest_rate = 0.22
            shares = np.array([0.28, 0.22, 0.15, 0.35], dtype=float)
        elif strategy == "ai_lead":
            invest_rate = 0.23
            shares = np.array([0.22, 0.22, 0.38, 0.18], dtype=float)
        else:
            invest_rate = 0.22
            shares = np.array([0.35, 0.25, 0.20, 0.20], dtype=float)

        total_investment = base_y * invest_rate
        I_K, I_D, I_AI, I_H = total_investment * shares
        C = max(1.0, base_y - total_investment)
        welfare += rho**idx * np.log(C)
        rows.append(
            {
                "year": year,
                "Y": base_y,
                "C": C,
                "K": K,
                "L": L,
                "D": D,
                "AI": AI,
                "H": H,
                "A": A,
                "I_K": I_K,
                "I_D": I_D,
                "I_AI": I_AI,
                "I_H": I_H,
                "investment_rate": invest_rate,
            }
        )

        K, D, AI, H, A = _dynamic_transition(K, D, AI, H, A, I_K, I_D, I_AI, I_H)
        L *= 1.006

    path = pd.DataFrame(rows)
    summary = {
        "welfare": float(welfare),
        "GDP_2035": float(path["Y"].iloc[-1]),
        "consumption_2035": float(path["C"].iloc[-1]),
        "D_2035": float(path["D"].iloc[-1]),
        "AI_2035": float(path["AI"].iloc[-1]),
        "H_2035": float(path["H"].iloc[-1]),
    }
    return path, summary


def compare_dynamic_strategies(macro: pd.DataFrame, shock_2028: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare the main strategies requested by exercise 8."""

    labels = {
        "balanced": "Đầu tư trải đều",
        "front_load": "Front-load",
        "human_first": "Nhân lực đi trước",
        "ai_lead": "AI dẫn dắt",
    }
    paths = []
    summaries = []
    for code, label in labels.items():
        path, summary = simulate_dynamic_strategy(macro, strategy=code, shock_2028=shock_2028)
        path["strategy"] = code
        path["strategy_name"] = label
        paths.append(path)
        summaries.append({"strategy": code, "strategy_name": label, **summary})
    opt_path, opt_summary = optimize_dynamic_slsqp(macro, shock_2028=shock_2028)
    opt_path["strategy"] = "slsqp_optimal"
    opt_path["strategy_name"] = "SLSQP tối ưu"
    paths.append(opt_path)
    summaries.append({"strategy": "slsqp_optimal", "strategy_name": "SLSQP tối ưu", **opt_summary})
    bellman_path, bellman_summary = bellman_dynamic_program(macro, shock_2028=shock_2028)
    bellman_path["strategy"] = "bellman_dp"
    bellman_path["strategy_name"] = "Bellman đệ quy"
    paths.append(bellman_path)
    summaries.append({"strategy": "bellman_dp", "strategy_name": "Bellman đệ quy", **bellman_summary})
    return pd.concat(paths, ignore_index=True), pd.DataFrame(summaries)


def shock_adjustment_analysis(macro: pd.DataFrame) -> pd.DataFrame:
    """Compare post-2028 investment adjustment with and without the shock."""

    base_paths, _ = compare_dynamic_strategies(macro, shock_2028=False)
    shock_paths, _ = compare_dynamic_strategies(macro, shock_2028=True)
    invest_cols = ["I_K", "I_D", "I_AI", "I_H", "investment_rate", "Y", "C"]
    base = base_paths[base_paths["year"] >= 2028][["strategy", "strategy_name", "year", *invest_cols]]
    shock = shock_paths[shock_paths["year"] >= 2028][["strategy", "year", *invest_cols]]
    merged = shock.merge(base, on=["strategy", "year"], suffixes=("_shock", "_base"))
    rows = []
    for _, row in merged.iterrows():
        for col in invest_cols:
            base_value = row[f"{col}_base"]
            shock_value = row[f"{col}_shock"]
            rows.append(
                {
                    "strategy": row["strategy"],
                    "strategy_name": row["strategy_name"],
                    "year": int(row["year"]),
                    "variable": col,
                    "base": base_value,
                    "shock": shock_value,
                    "delta": shock_value - base_value,
                    "delta_pct": (shock_value / max(abs(base_value), 1e-9) - 1.0) * 100,
                }
            )
    return pd.DataFrame(rows)


def _simulate_controls(macro: pd.DataFrame, controls: np.ndarray, shock_2028: bool = False, rho: float = 0.97) -> tuple[pd.DataFrame, float]:
    """Simulate state dynamics from an explicit T x 5 control matrix."""

    tfp = estimate_tfp(macro)
    K, L, D, AI, H = 27500.0, 53.9, 20.3, 86.0, 30.0
    A = float(tfp["TFP_A"].iloc[-1]) * 1.012
    rows = []
    welfare = 0.0
    for idx, year in enumerate(range(2026, 2036)):
        invest_rate = float(controls[idx, 0])
        shares = np.asarray(controls[idx, 1:5], dtype=float)
        shares = shares / max(shares.sum(), 1e-9)
        Y = _cobb_douglas(A, K, L, D, AI, H)
        if shock_2028 and year == 2028:
            Y *= 0.92
        total_investment = Y * invest_rate
        I_K, I_D, I_AI, I_H = total_investment * shares
        C = max(1.0, Y - total_investment)
        welfare += rho**idx * np.log(C)
        rows.append(
            {
                "year": year,
                "Y": Y,
                "C": C,
                "K": K,
                "L": L,
                "D": D,
                "AI": AI,
                "H": H,
                "A": A,
                "I_K": I_K,
                "I_D": I_D,
                "I_AI": I_AI,
                "I_H": I_H,
                "investment_rate": invest_rate,
            }
        )
        K, D, AI, H, A = _dynamic_transition(K, D, AI, H, A, I_K, I_D, I_AI, I_H)
        L *= 1.006
    return pd.DataFrame(rows), float(welfare)


def optimize_dynamic_slsqp(macro: pd.DataFrame, shock_2028: bool = False, rho: float = 0.97) -> tuple[pd.DataFrame, dict[str, float]]:
    """Solve exercise 8 with SLSQP over annual investment rates and shares."""

    T = 10
    base_share = np.array([0.22, 0.35, 0.25, 0.20, 0.20], dtype=float)
    x0 = np.tile(base_share, T)
    bounds = []
    constraints = []
    for t in range(T):
        bounds.append((0.12, 0.32))
        for _ in range(4):
            bounds.append((0.02, 0.80))
        start = t * 5 + 1
        constraints.append({"type": "eq", "fun": lambda z, start=start: np.sum(z[start : start + 4]) - 1.0})

    def objective(z: np.ndarray) -> float:
        _, welfare = _simulate_controls(macro, z.reshape(T, 5), shock_2028=shock_2028, rho=rho)
        return -welfare

    res = minimize(objective, x0, method="SLSQP", bounds=bounds, constraints=constraints, options={"maxiter": 160, "ftol": 1e-7, "disp": False})
    controls = res.x.reshape(T, 5) if res.success else x0.reshape(T, 5)
    path, welfare = _simulate_controls(macro, controls, shock_2028=shock_2028, rho=rho)
    summary = {
        "welfare": float(welfare),
        "GDP_2035": float(path["Y"].iloc[-1]),
        "consumption_2035": float(path["C"].iloc[-1]),
        "D_2035": float(path["D"].iloc[-1]),
        "AI_2035": float(path["AI"].iloc[-1]),
        "H_2035": float(path["H"].iloc[-1]),
        "solver_success": float(bool(res.success)),
    }
    return path, summary


def _nearest_grid_index(grid: np.ndarray, value: float) -> int:
    return int(np.argmin(np.abs(grid - value)))


def _bellman_controls(action: str, idx: int) -> tuple[float, np.ndarray]:
    """Return a finite action used by the Bellman recursion."""

    actions = {
        "balanced": (0.22, np.array([0.35, 0.25, 0.20, 0.20], dtype=float)),
        "front_load": (0.30 if idx <= 2 else 0.16, np.array([0.30, 0.28, 0.24, 0.18], dtype=float)),
        "capital_deepening": (0.23, np.array([0.45, 0.20, 0.15, 0.20], dtype=float)),
        "digital_fast": (0.23, np.array([0.25, 0.45, 0.15, 0.15], dtype=float)),
        "ai_lead": (0.23, np.array([0.22, 0.22, 0.38, 0.18], dtype=float)),
        "human_first": (0.22, np.array([0.28, 0.22, 0.15, 0.35], dtype=float)),
    }
    return actions[action]


def _dynamic_step(
    K: float,
    L: float,
    D: float,
    AI: float,
    H: float,
    A: float,
    idx: int,
    year: int,
    action: str,
    shock_2028: bool,
) -> tuple[dict[str, float | str], tuple[float, float, float, float, float]]:
    invest_rate, shares = _bellman_controls(action, idx)
    Y = _cobb_douglas(A, K, L, D, AI, H)
    if shock_2028 and year == 2028:
        Y *= 0.92
    total_investment = Y * invest_rate
    I_K, I_D, I_AI, I_H = total_investment * shares
    C = max(1.0, Y - total_investment)
    next_K, next_D, next_AI, next_H, next_A = _dynamic_transition(K, D, AI, H, A, I_K, I_D, I_AI, I_H)
    row = {
        "year": float(year),
        "Y": Y,
        "C": C,
        "K": K,
        "L": L,
        "D": D,
        "AI": AI,
        "H": H,
        "A": A,
        "I_K": float(I_K),
        "I_D": float(I_D),
        "I_AI": float(I_AI),
        "I_H": float(I_H),
        "investment_rate": invest_rate,
        "bellman_action": action,
    }
    return row, (next_K, next_D, next_AI, next_H, next_A)


def bellman_dynamic_program(macro: pd.DataFrame, shock_2028: bool = False, rho: float = 0.97) -> tuple[pd.DataFrame, dict[str, float]]:
    """Finite-horizon Bellman recursion benchmark for exercise 8.

    The continuous dynamic problem is approximated on a compact grid over
    ``K, D, AI, H, A`` and a finite policy-action set. This gives a genuine
    backward Bellman recursion that can be compared with SLSQP in the
    dashboard without requiring a slow high-dimensional exact DP.
    """

    tfp = estimate_tfp(macro)
    A0 = float(tfp["TFP_A"].iloc[-1]) * 1.012
    grids = {
        "K": np.linspace(26000.0, 50000.0, 6),
        "D": np.linspace(20.0, 55.0, 6),
        "AI": np.linspace(80.0, 220.0, 6),
        "H": np.linspace(30.0, 60.0, 5),
        "A": A0 * np.linspace(0.98, 1.12, 5),
    }
    actions = ("balanced", "front_load", "capital_deepening", "digital_fast", "ai_lead", "human_first")
    years = list(range(2026, 2036))
    L_path = {idx: 53.9 * (1.006**idx) for idx in range(len(years) + 1)}
    values: dict[tuple[int, int, int, int, int, int], float] = {}
    policy: dict[tuple[int, int, int, int, int, int], str] = {}

    for state in np.ndindex(len(grids["K"]), len(grids["D"]), len(grids["AI"]), len(grids["H"]), len(grids["A"])):
        values[(len(years), *state)] = 0.0

    for idx in reversed(range(len(years))):
        year = years[idx]
        for k_i, d_i, ai_i, h_i, a_i in np.ndindex(len(grids["K"]), len(grids["D"]), len(grids["AI"]), len(grids["H"]), len(grids["A"])):
            K = float(grids["K"][k_i])
            D = float(grids["D"][d_i])
            AI = float(grids["AI"][ai_i])
            H = float(grids["H"][h_i])
            A = float(grids["A"][a_i])
            best_value = -np.inf
            best_action = actions[0]
            for action in actions:
                row, next_state_values = _dynamic_step(K, L_path[idx], D, AI, H, A, idx, year, action, shock_2028)
                next_key = (
                    idx + 1,
                    _nearest_grid_index(grids["K"], next_state_values[0]),
                    _nearest_grid_index(grids["D"], next_state_values[1]),
                    _nearest_grid_index(grids["AI"], next_state_values[2]),
                    _nearest_grid_index(grids["H"], next_state_values[3]),
                    _nearest_grid_index(grids["A"], next_state_values[4]),
                )
                candidate = float(np.log(row["C"])) + rho * values[next_key]
                if candidate > best_value:
                    best_value = candidate
                    best_action = action
            key = (idx, k_i, d_i, ai_i, h_i, a_i)
            values[key] = best_value
            policy[key] = best_action

    state_values = (27500.0, 20.3, 86.0, 30.0, A0)
    state_idx = (
        _nearest_grid_index(grids["K"], state_values[0]),
        _nearest_grid_index(grids["D"], state_values[1]),
        _nearest_grid_index(grids["AI"], state_values[2]),
        _nearest_grid_index(grids["H"], state_values[3]),
        _nearest_grid_index(grids["A"], state_values[4]),
    )
    rows = []
    welfare = 0.0
    for idx, year in enumerate(years):
        key = (idx, *state_idx)
        action = policy[key]
        K = float(grids["K"][state_idx[0]])
        D = float(grids["D"][state_idx[1]])
        AI = float(grids["AI"][state_idx[2]])
        H = float(grids["H"][state_idx[3]])
        A = float(grids["A"][state_idx[4]])
        row, next_state_values = _dynamic_step(K, L_path[idx], D, AI, H, A, idx, year, action, shock_2028)
        welfare += rho**idx * np.log(float(row["C"]))
        rows.append(row)
        state_idx = (
            _nearest_grid_index(grids["K"], next_state_values[0]),
            _nearest_grid_index(grids["D"], next_state_values[1]),
            _nearest_grid_index(grids["AI"], next_state_values[2]),
            _nearest_grid_index(grids["H"], next_state_values[3]),
            _nearest_grid_index(grids["A"], next_state_values[4]),
        )
    path = pd.DataFrame(rows)
    summary = {
        "welfare": float(welfare),
        "GDP_2035": float(path["Y"].iloc[-1]),
        "consumption_2035": float(path["C"].iloc[-1]),
        "D_2035": float(path["D"].iloc[-1]),
        "AI_2035": float(path["AI"].iloc[-1]),
        "H_2035": float(path["H"].iloc[-1]),
        "solver_success": 1.0,
        "bellman_grid_states": float(len(grids["K"]) * len(grids["D"]) * len(grids["AI"]) * len(grids["H"]) * len(grids["A"])),
    }
    return path, summary
