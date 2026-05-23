"""Cobb-Douglas growth accounting and medium-term scenario simulation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .constants import PRODUCTION_COEFFICIENTS, PRODUCTION_SUPPORT_SERIES, SCENARIO_POLICIES


def _production(K: np.ndarray, L: np.ndarray, D: np.ndarray, AI: np.ndarray, H: np.ndarray, A: np.ndarray | float) -> np.ndarray:
    c = PRODUCTION_COEFFICIENTS
    return A * (K ** c["K"]) * (L ** c["L"]) * (D ** c["D"]) * (AI ** c["AI"]) * (H ** c["H"])


def estimate_tfp(macro: pd.DataFrame) -> pd.DataFrame:
    """Estimate TFP by solving the extended Cobb-Douglas equation backward."""

    series = PRODUCTION_SUPPORT_SERIES
    y = macro["GDP_trillion_VND"].to_numpy(dtype=float)
    a = y / _production(
        series["K"],
        series["L"],
        series["D"],
        series["AI"],
        series["H"],
        A=1.0,
    )
    out = macro[["year", "GDP_trillion_VND", "GDP_growth_pct", "digital_economy_share_GDP_pct"]].copy()
    out["K_capital_trillion_VND"] = series["K"]
    out["L_labor_million"] = series["L"]
    out["D_digital_share_pct"] = series["D"]
    out["AI_digital_firms_thousand"] = series["AI"]
    out["H_trained_labor_pct"] = series["H"]
    out["TFP_A"] = a
    return out


def fitted_output(macro: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Predict GDP using the mean TFP of 2020-2025 and return MAPE."""

    tfp = estimate_tfp(macro)
    a_bar = float(tfp["TFP_A"].mean())
    series = PRODUCTION_SUPPORT_SERIES
    y_hat = _production(series["K"], series["L"], series["D"], series["AI"], series["H"], A=a_bar)
    out = tfp[["year", "GDP_trillion_VND", "TFP_A"]].copy()
    out["GDP_predicted_trillion_VND"] = y_hat
    out["abs_pct_error"] = (out["GDP_predicted_trillion_VND"] - out["GDP_trillion_VND"]).abs() / out["GDP_trillion_VND"] * 100
    return out, float(out["abs_pct_error"].mean())


def growth_decomposition(macro: pd.DataFrame) -> pd.DataFrame:
    """Decompose average log GDP growth from 2020 to 2025."""

    tfp = estimate_tfp(macro)
    years = float(tfp["year"].iloc[-1] - tfp["year"].iloc[0])
    total = np.log(tfp["GDP_trillion_VND"].iloc[-1] / tfp["GDP_trillion_VND"].iloc[0]) / years
    components = {
        "TFP": np.log(tfp["TFP_A"].iloc[-1] / tfp["TFP_A"].iloc[0]) / years,
        "K": PRODUCTION_COEFFICIENTS["K"]
        * np.log(tfp["K_capital_trillion_VND"].iloc[-1] / tfp["K_capital_trillion_VND"].iloc[0])
        / years,
        "L": PRODUCTION_COEFFICIENTS["L"]
        * np.log(tfp["L_labor_million"].iloc[-1] / tfp["L_labor_million"].iloc[0])
        / years,
        "D": PRODUCTION_COEFFICIENTS["D"]
        * np.log(tfp["D_digital_share_pct"].iloc[-1] / tfp["D_digital_share_pct"].iloc[0])
        / years,
        "AI": PRODUCTION_COEFFICIENTS["AI"]
        * np.log(tfp["AI_digital_firms_thousand"].iloc[-1] / tfp["AI_digital_firms_thousand"].iloc[0])
        / years,
        "H": PRODUCTION_COEFFICIENTS["H"]
        * np.log(tfp["H_trained_labor_pct"].iloc[-1] / tfp["H_trained_labor_pct"].iloc[0])
        / years,
    }
    rows = []
    for name, value in components.items():
        rows.append(
            {
                "component": name,
                "annual_log_contribution_pct_point": value * 100,
                "share_of_growth_pct": value / total * 100 if total else np.nan,
            }
        )
    out = pd.DataFrame(rows)
    out.loc[len(out)] = {
        "component": "Total",
        "annual_log_contribution_pct_point": total * 100,
        "share_of_growth_pct": 100.0,
    }
    return out


def forecast_2030(macro: pd.DataFrame) -> pd.DataFrame:
    """Forecast 2026-2030 using the scenario stated in exercise 1.4.4."""

    tfp = estimate_tfp(macro)
    base = tfp.iloc[-1]
    years = np.arange(2025, 2031)
    rows = []
    for year in years:
        step = year - 2025
        K = base["K_capital_trillion_VND"] * (1.06**step)
        L = base["L_labor_million"] * (1.006**step)
        D = np.interp(year, [2025, 2030], [base["D_digital_share_pct"], 30.0])
        AI = np.interp(year, [2025, 2030], [base["AI_digital_firms_thousand"], 100.0])
        H = np.interp(year, [2025, 2030], [base["H_trained_labor_pct"], 35.0])
        A = base["TFP_A"] * (1.012**step)
        Y = float(_production(np.array([K]), np.array([L]), np.array([D]), np.array([AI]), np.array([H]), A=np.array([A]))[0])
        rows.append({"year": year, "K": K, "L": L, "D": D, "AI": AI, "H": H, "TFP_A": A, "GDP_trillion_VND": Y})
    return pd.DataFrame(rows)


def var_extension_forecast(macro: pd.DataFrame, horizon: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Small VAR(1) extension for M1 in exercise 12.

    The assignment says M1 can add VAR/LSTM. With only six annual observations
    (2020-2025), LSTM would be statistically unjustified, so this function uses
    a transparent ridge-regularized VAR(1) on log macro/support variables and
    documents that choice in the returned metadata.
    """

    tfp = estimate_tfp(macro)
    cols = [
        "GDP_trillion_VND",
        "K_capital_trillion_VND",
        "L_labor_million",
        "D_digital_share_pct",
        "AI_digital_firms_thousand",
        "H_trained_labor_pct",
        "TFP_A",
    ]
    values = np.log(tfp[cols].to_numpy(dtype=float))
    y = values[1:]
    x = np.column_stack([np.ones(len(values) - 1), values[:-1]])
    ridge = 1e-3
    penalty = np.eye(x.shape[1]) * ridge
    penalty[0, 0] = 0.0
    coef = np.linalg.solve(x.T @ x + penalty, x.T @ y)

    current = values[-1].copy()
    rows = []
    for step in range(1, horizon + 1):
        current = np.r_[1.0, current] @ coef
        level = np.exp(current)
        row = {"year": int(tfp["year"].iloc[-1] + step)}
        row.update(dict(zip(cols, level)))
        rows.append(row)
    forecast = pd.DataFrame(rows)
    metadata = pd.DataFrame(
        [
            {
                "model": "VAR(1) ridge log-level",
                "training_observations": int(len(tfp)),
                "forecast_horizon_years": int(horizon),
                "lstm_status": "Không dùng LSTM vì dữ liệu thường niên 2020-2025 chỉ có 6 quan sát, không đủ để huấn luyện mạng sâu đáng tin cậy.",
            }
        ]
    )
    return forecast, metadata


def simulate_policy_path(
    macro: pd.DataFrame,
    shares: tuple[float, float, float, float],
    start_year: int = 2026,
    end_year: int = 2030,
    policy_budget_pct_gdp: float = 6.0,
) -> pd.DataFrame:
    """Simulate a policy path from 2026 to 2030 for shares over K/D/AI/H.

    This is a compact teaching simulation, not a full CGE model. It keeps the
    Cobb-Douglas core from exercise 1 and lets policy shares influence stock
    accumulation, digital penetration, AI capacity, trained labor and TFP.
    """

    tfp = estimate_tfp(macro)
    base = tfp.iloc[-1]
    K = float(base["K_capital_trillion_VND"])
    L = float(base["L_labor_million"])
    D = float(base["D_digital_share_pct"])
    AI = float(base["AI_digital_firms_thousand"])
    H = float(base["H_trained_labor_pct"])
    A = float(base["TFP_A"])
    GDP = float(base["GDP_trillion_VND"])
    sK, sD, sAI, sH = shares
    rows = []

    for year in range(start_year, end_year + 1):
        budget = GDP * policy_budget_pct_gdp / 100.0
        K = K * (1.045 + 0.020 * sK) + 0.18 * sK * budget
        L = L * 1.006
        D = min(45.0, D + 0.90 + 4.20 * sD + 1.20 * sH)
        AI = min(170.0, AI + 3.00 + 20.0 * sAI + 4.0 * sH)
        H = min(55.0, H + 0.45 + 3.80 * sH)
        A = A * (1.006 + 0.006 * sD + 0.007 * sAI + 0.007 * sH)
        GDP = float(_production(np.array([K]), np.array([L]), np.array([D]), np.array([AI]), np.array([H]), A=np.array([A]))[0])
        rows.append(
            {
                "year": year,
                "K": K,
                "L": L,
                "D": D,
                "AI": AI,
                "H": H,
                "TFP_A": A,
                "GDP_trillion_VND": GDP,
                "policy_budget_trillion_VND": budget,
            }
        )
    return pd.DataFrame(rows)


def scenario_comparison(
    macro: pd.DataFrame,
    s5_shares: tuple[float, float, float, float] | None = None,
    policy_budget_pct_gdp: float = 6.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the five policy scenarios required by exercise 12."""

    policies = list(SCENARIO_POLICIES)
    if s5_shares is None:
        s5_shares = (0.33, 0.27, 0.20, 0.20)
    base_gdp = float(macro.iloc[-1]["GDP_trillion_VND"])
    paths = []
    summary = []
    for policy in policies:
        path = simulate_policy_path(macro, policy.shares, policy_budget_pct_gdp=policy_budget_pct_gdp)
        path["scenario"] = policy.code
        path["scenario_name"] = policy.name
        paths.append(path)
        last = path.iloc[-1]
        summary.append(
            {
                "scenario": policy.code,
                "scenario_name": policy.name,
                "GDP_2030_trillion_VND": last["GDP_trillion_VND"],
                "CAGR_2025_2030_pct": ((last["GDP_trillion_VND"] / base_gdp) ** (1 / 5) - 1) * 100,
                "digital_share_2030_pct": last["D"],
                "AI_capacity_2030_index": last["AI"],
                "trained_labor_2030_pct": last["H"],
                "K_share": policy.shares[0],
                "D_share": policy.shares[1],
                "AI_share": policy.shares[2],
                "H_share": policy.shares[3],
            }
        )

    s5_path = simulate_policy_path(macro, s5_shares, policy_budget_pct_gdp=policy_budget_pct_gdp)
    s5_path["scenario"] = "S5"
    s5_path["scenario_name"] = "Tối ưu cân bằng"
    paths.append(s5_path)
    last = s5_path.iloc[-1]
    summary.append(
        {
            "scenario": "S5",
            "scenario_name": "Tối ưu cân bằng",
            "GDP_2030_trillion_VND": last["GDP_trillion_VND"],
            "CAGR_2025_2030_pct": ((last["GDP_trillion_VND"] / base_gdp) ** (1 / 5) - 1) * 100,
            "digital_share_2030_pct": last["D"],
            "AI_capacity_2030_index": last["AI"],
            "trained_labor_2030_pct": last["H"],
            "K_share": s5_shares[0],
            "D_share": s5_shares[1],
            "AI_share": s5_shares[2],
            "H_share": s5_shares[3],
        }
    )
    return pd.concat(paths, ignore_index=True), pd.DataFrame(summary)
