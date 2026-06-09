"""Integrated scenario helpers for the Streamlit dashboard."""

from __future__ import annotations

import pandas as pd
import numpy as np

from .allocation import derive_s5_shares
from .constants import SCENARIO_POLICIES
from .constants import ITEMS, PARETO_ENVIRONMENT
from .labor import solve_labor_allocation
from .production import scenario_comparison
from .risk import gini
from .rl_policy import ACTION_ALLOCATIONS, ACTION_NAMES, evaluate_fixed_policy, evaluate_q_policy, policy_for_states, train_q_learning


RUBRIC_POLICY_SHARES = {
    "RB1": ("Cơ sở", "Kịch bản trung tính, gần phương án cân bằng a1 trong RL.", (0.40, 0.25, 0.15, 0.20)),
    "RB2": ("AI-Centric", "Ưu tiên AI, dữ liệu lớn, bán dẫn và trung tâm dữ liệu.", (0.20, 0.20, 0.45, 0.15)),
    "RB3": ("Cân bằng vùng", "Ưu tiên vùng yếu và nhân lực để giảm bất bình đẳng vùng.", (0.30, 0.20, 0.10, 0.40)),
    "RB4": ("Xanh hóa", "Giảm phụ thuộc vốn vật chất, tăng chuyển đổi số và nhân lực để hạ phát thải.", (0.25, 0.35, 0.10, 0.30)),
    "RB5": ("Khủng hoảng", "Cú sốc bất lợi: giảm hiệu quả ngân sách và tăng trọng số chống chịu.", (0.45, 0.15, 0.10, 0.30)),
}


def readiness_map_table(regions: pd.DataFrame) -> pd.DataFrame:
    """Return a map-ready M2 table for Digital Index and AI Readiness.

    The dashboard uses the bundled Vietnam GeoJSON boundary as the real map
    layer and places the six socio-economic regional readiness scores on top.
    """

    centroids = {
        "Northern Midlands and Mountains": (22.4, 104.1),
        "Red River Delta": (21.1, 105.8),
        "North Central and South Central Coast": (16.2, 108.0),
        "Central Highlands": (13.7, 108.0),
        "Southeast": (11.0, 106.7),
        "Mekong Delta": (10.1, 105.7),
    }
    out = regions.copy()
    out["lat"] = out["region_name_en"].map(lambda name: centroids[name][0])
    out["lon"] = out["region_name_en"].map(lambda name: centroids[name][1])
    out["digital_ai_readiness_score"] = 0.50 * out["digital_index_0_100"] + 0.50 * out["ai_readiness_0_100"]
    out["readiness_gap"] = out["digital_index_0_100"] - out["ai_readiness_0_100"]
    return out.sort_values("digital_ai_readiness_score", ascending=False).reset_index(drop=True)


def scenario_labor_model_results(sectors: pd.DataFrame, shares: tuple[float, float, float, float], budget: float = 30000.0) -> dict[str, float | bool | str]:
    """Run the exercise-9 PuLP labor model under a scenario budget split."""

    ai_budget = float(shares[2] * budget)
    h_budget = float(shares[3] * budget)
    ai_h_budget = max(1.0, ai_budget + h_budget)
    ai_ratio = shares[2] / max(shares[2] + shares[3], 1e-9)
    h_ratio = shares[3] / max(shares[2] + shares[3], 1e-9)
    labor, summary = solve_labor_allocation(
        sectors,
        budget=ai_h_budget,
        sector_cap=None,
        max_displaced_share=0.05,
        ai_budget=ai_budget,
        h_budget=h_budget,
    )
    if not summary["success"]:
        return {
            "labor_model_success": False,
            "labor_model_status": str(summary["status"]),
            "net_jobs_model": 0.0,
            "displaced_jobs_model": 0.0,
            "retraining_capacity_model": 0.0,
            "ai_budget_used_model": 0.0,
            "h_budget_used_model": 0.0,
            "scenario_ai_ratio": ai_ratio,
            "scenario_h_ratio": h_ratio,
        }
    return {
        "labor_model_success": True,
        "labor_model_status": str(summary["status"]),
        "net_jobs_model": float(summary["total_net_jobs"]),
        "displaced_jobs_model": float(summary["total_displaced_jobs"]),
        "retraining_capacity_model": float(summary["total_retraining_capacity"]),
        "ai_budget_used_model": float(summary["ai_budget_used"]),
        "h_budget_used_model": float(summary["h_budget_used"]),
        "scenario_ai_ratio": ai_ratio,
        "scenario_h_ratio": h_ratio,
    }


def scenario_risk_model_results(regions: pd.DataFrame, shares: tuple[float, float, float, float], budget: float = 50000.0) -> dict[str, float]:
    """Evaluate scenario risk using the same region-item structure as M5."""

    region_weights = regions["grdp_trillion_VND"].to_numpy(dtype=float)
    region_weights = region_weights / region_weights.sum()
    item_budget = np.asarray(shares, dtype=float) * budget
    allocation = np.outer(region_weights, item_budget)
    env = PARETO_ENVIRONMENT
    dependency_weight = np.array([0.18, 0.22, 0.42, -0.20], dtype=float)
    return {
        "emission_index": float((env["emission"] * (allocation[:, ITEMS.index("I")] + allocation[:, ITEMS.index("AI")])).sum()),
        "cyber_risk_index": float((env["cyber_risk"] * allocation[:, ITEMS.index("AI")]).sum() - (env["risk_reduction"] * allocation[:, ITEMS.index("H")]).sum()),
        "dependency_index": float(np.maximum(0.0, allocation @ dependency_weight).sum()),
        "region_gini": gini(allocation.sum(axis=1)),
    }


def integrated_scenario_summary(
    macro: pd.DataFrame,
    sectors: pd.DataFrame,
    regions: pd.DataFrame,
    policy_budget_pct_gdp: float = 6.0,
) -> tuple[pd.DataFrame, pd.DataFrame, tuple[float, float, float, float]]:
    """Run M1-M5 outputs for the five policy scenarios."""

    s5_shares = derive_s5_shares(regions)
    paths, summary = scenario_comparison(macro, s5_shares=s5_shares, policy_budget_pct_gdp=policy_budget_pct_gdp)
    share_lookup = {p.code: p.shares for p in SCENARIO_POLICIES}
    share_lookup["S5"] = s5_shares
    rows = []
    for _, row in summary.iterrows():
        shares = share_lookup[row["scenario"]]
        labor = scenario_labor_model_results(sectors, shares)
        risk = scenario_risk_model_results(regions, shares)
        rows.append(
            {
                **row.to_dict(),
                **labor,
                "emission_index": risk["emission_index"],
                "cyber_risk_index": risk["cyber_risk_index"],
                "dependency_index": risk["dependency_index"],
                "region_gini": risk["region_gini"],
            }
        )
    return paths, pd.DataFrame(rows), s5_shares


def rubric_policy_summary(
    macro: pd.DataFrame,
    sectors: pd.DataFrame,
    regions: pd.DataFrame,
    policy_budget_pct_gdp: float = 6.0,
) -> pd.DataFrame:
    """Compute the five scenario labels used in the Bài 12 rubric."""

    rows = []
    base_gdp = float(macro.iloc[-1]["GDP_trillion_VND"])
    for code, (label, description, shares) in RUBRIC_POLICY_SHARES.items():
        paths, summary = scenario_comparison(macro, s5_shares=shares, policy_budget_pct_gdp=policy_budget_pct_gdp)
        row = summary[summary["scenario"] == "S5"].iloc[0].to_dict()
        labor = scenario_labor_model_results(sectors, shares)
        risk = scenario_risk_model_results(regions, shares)
        shock_factor = 0.92 if label == "Khủng hoảng" else 1.0
        gdp_2030 = float(row["GDP_2030_trillion_VND"]) * shock_factor
        rows.append(
            {
                "rubric_code": code,
                "rubric_label": label,
                "description": description,
                "GDP_2030_trillion_VND": gdp_2030,
                "CAGR_2025_2030_pct": ((gdp_2030 / base_gdp) ** (1 / 5) - 1) * 100,
                **labor,
                "emission_index": risk["emission_index"] * (1.10 if label == "Khủng hoảng" else 1.0),
                "cyber_risk_index": risk["cyber_risk_index"] * (1.20 if label == "Khủng hoảng" else 1.0),
                "dependency_index": risk["dependency_index"] * (1.25 if label == "Khủng hoảng" else 1.0),
                "K_share": shares[0],
                "D_share": shares[1],
                "AI_share": shares[2],
                "H_share": shares[3],
            }
        )
    return pd.DataFrame(rows)


def rl_policy_summary(episodes: int = 1000, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train the exercise-11 RL agent and return Bài-12 pipeline summaries."""

    q, _curve = train_q_learning(episodes=episodes, seed=seed)
    policy = policy_for_states(q)
    rows = [{"policy": "π* Q-learning", "reward": evaluate_q_policy(q, episodes=50, seed=seed)}]
    for action, name in ACTION_NAMES.items():
        allocation = ACTION_ALLOCATIONS[action]
        rows.append(
            {
                "policy": f"a{action} {name}",
                "reward": evaluate_fixed_policy(action, episodes=50),
                "K_share": allocation[0],
                "D_share": allocation[1],
                "AI_share": allocation[2],
                "H_share": allocation[3],
            }
        )
    return policy, pd.DataFrame(rows).sort_values("reward", ascending=False).reset_index(drop=True)


def rubric_scenario_mapping(summary: pd.DataFrame) -> pd.DataFrame:
    """Map assignment S1-S5 scenarios to the alternative rubric labels."""

    mapping = {
        "S1": "Truyền thống",
        "S2": "Số hóa nhanh",
        "S3": "AI dẫn dắt",
        "S4": "Bao trùm số",
        "S5": "Tối ưu cân bằng",
    }
    out = summary.copy()
    out["scenario_label_expected"] = out["scenario"].map(mapping).fillna(out["scenario_name"])
    out["rubric_label"] = out["scenario_label_expected"]
    return out
