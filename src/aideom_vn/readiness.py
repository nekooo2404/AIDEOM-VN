"""Digital readiness, sector priority and TOPSIS ranking models."""

from __future__ import annotations

import os
from collections.abc import Mapping

import numpy as np
import pandas as pd


SECTOR_PRIORITY_WEIGHTS = {
    "growth": 0.15,
    "productivity": 0.15,
    "spillover": 0.20,
    "export": 0.15,
    "employment": 0.10,
    "ai": 0.20,
    "risk": 0.15,
}

TOPSIS_CRITERIA = [
    "grdp_per_capita_million_VND",
    "fdi_registered_billion_USD",
    "digital_index_0_100",
    "ai_readiness_0_100",
    "trained_labor_pct",
    "rd_intensity_pct",
    "internet_penetration_pct",
    "gini_coef",
]

TOPSIS_EXPERT_WEIGHTS = np.array([0.10, 0.10, 0.15, 0.20, 0.15, 0.15, 0.05, 0.10], dtype=float)
TOPSIS_BENEFIT = np.array([True, True, True, True, True, True, True, False])

TOPSIS_CRITERIA_LABELS = {
    "grdp_per_capita_million_VND": "GRDP/người",
    "fdi_registered_billion_USD": "FDI",
    "digital_index_0_100": "Digital Index",
    "ai_readiness_0_100": "AI Readiness",
    "trained_labor_pct": "LĐ đào tạo",
    "rd_intensity_pct": "R&D/GRDP",
    "internet_penetration_pct": "Internet",
    "gini_coef": "Gini",
}


def normalize_topsis_weights(weights: np.ndarray | list[float] | tuple[float, ...]) -> np.ndarray:
    """Normalize a TOPSIS weight vector and reject invalid all-zero vectors."""

    parsed = np.maximum(np.asarray(weights, dtype=float), 0.0)
    if parsed.shape[0] != len(TOPSIS_CRITERIA):
        raise ValueError(f"Expected {len(TOPSIS_CRITERIA)} TOPSIS weights")
    total = float(parsed.sum())
    if total <= 0.0:
        raise ValueError("At least one TOPSIS weight must be positive")
    return parsed / total


def topsis_weight_mapping_to_array(weights: Mapping[str, float]) -> np.ndarray:
    """Convert a criteria->weight mapping into the TOPSIS vector order."""

    return normalize_topsis_weights([float(weights.get(criterion, 0.0)) for criterion in TOPSIS_CRITERIA])


def rescale_topsis_ai_weight(weight_ai: float, base_weights: np.ndarray | None = None) -> np.ndarray:
    """Set the AI-readiness weight and rescale all other criteria to sum to one."""

    weight_ai = float(weight_ai)
    if not 0.0 <= weight_ai <= 1.0:
        raise ValueError("AI weight must be in [0, 1]")
    base = normalize_topsis_weights(base_weights if base_weights is not None else TOPSIS_EXPERT_WEIGHTS)
    ai_idx = TOPSIS_CRITERIA.index("ai_readiness_0_100")
    other_idx = [i for i in range(len(base)) if i != ai_idx]
    weights = base.copy()
    other_total = float(base[other_idx].sum())
    if weight_ai >= 1.0 or other_total <= 0.0:
        weights[:] = 0.0
    else:
        weights[other_idx] = base[other_idx] * (1.0 - weight_ai) / other_total
    weights[ai_idx] = weight_ai
    return normalize_topsis_weights(weights)


def _minmax(series: pd.Series, reverse: bool = False) -> pd.Series:
    values = series.astype(float)
    lo = values.min()
    hi = values.max()
    if np.isclose(hi, lo):
        return pd.Series(np.zeros(len(values)), index=series.index)
    if reverse:
        return (hi - values) / (hi - lo)
    return (values - lo) / (hi - lo)


def sector_priority(
    sectors: pd.DataFrame,
    weights: dict[str, float] | None = None,
    gdp_2024_trillion_vnd: float = 11511.9,
) -> pd.DataFrame:
    """Compute the sector priority index from exercise 3."""

    weights = weights or SECTOR_PRIORITY_WEIGHTS
    df = sectors.copy()
    df["productivity_million_VND_per_worker"] = (
        gdp_2024_trillion_vnd * df["gdp_share_2024_pct"] / 100.0 / df["labor_million"]
    )
    normalized = pd.DataFrame(
        {
            "growth": _minmax(df["growth_rate_2024_pct"]),
            "productivity": _minmax(df["productivity_million_VND_per_worker"]),
            "spillover": _minmax(df["spillover_coef_0_1"]),
            "export": _minmax(df["export_billion_USD"]),
            "employment": _minmax(df["labor_million"]),
            "ai": _minmax(df["ai_readiness_0_100"]),
            "risk_penalty": _minmax(df["automation_risk_pct"]),
        }
    )
    score = (
        weights["growth"] * normalized["growth"]
        + weights["productivity"] * normalized["productivity"]
        + weights["spillover"] * normalized["spillover"]
        + weights["export"] * normalized["export"]
        + weights["employment"] * normalized["employment"]
        + weights["ai"] * normalized["ai"]
        - weights["risk"] * normalized["risk_penalty"]
    )
    out = pd.concat([df, normalized], axis=1)
    out["priority_score"] = score
    out["priority_rank"] = out["priority_score"].rank(ascending=False, method="min").astype(int)
    return out.sort_values("priority_score", ascending=False).reset_index(drop=True)


def ai_weight_sensitivity(sectors: pd.DataFrame, values: list[float] | None = None) -> pd.DataFrame:
    """Run the priority ranking while varying the AI readiness weight."""

    if values is None:
        values = [round(v, 2) for v in np.arange(0.05, 0.401, 0.05)]
    base = SECTOR_PRIORITY_WEIGHTS.copy()
    rows = []
    for ai_weight in values:
        other_keys = [k for k in base if k != "ai"]
        other_total = sum(base[k] for k in other_keys)
        scaled = {k: base[k] * (1.0 - ai_weight) / other_total for k in other_keys}
        scaled["ai"] = ai_weight
        ranked = sector_priority(sectors, scaled)
        for _, row in ranked.iterrows():
            rows.append(
                {
                    "ai_weight": ai_weight,
                    "sector_name_vi": row["sector_name_vi"],
                    "priority_score": row["priority_score"],
                    "rank": row["priority_rank"],
                }
            )
    return pd.DataFrame(rows)


def policy_weight_comparison(sectors: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare growth-oriented and inclusive sector priority weights."""

    profiles = {
        "Định hướng tăng trưởng": {
            "growth": 0.22,
            "productivity": 0.22,
            "spillover": 0.12,
            "export": 0.20,
            "employment": 0.06,
            "ai": 0.14,
            "risk": 0.04,
        },
        "Định hướng bao trùm": {
            "growth": 0.08,
            "productivity": 0.10,
            "spillover": 0.24,
            "export": 0.06,
            "employment": 0.24,
            "ai": 0.10,
            "risk": 0.18,
        },
    }
    rankings = []
    top3 = []
    for profile, weights in profiles.items():
        ranked = sector_priority(sectors, weights)
        ranked["profile"] = profile
        rankings.append(ranked[["profile", "sector_name_vi", "priority_score", "priority_rank"]])
        top = ranked.head(3).copy()
        top["top_position"] = range(1, 4)
        top3.append(top[["profile", "top_position", "sector_name_vi", "priority_score"]])
    return pd.concat(rankings, ignore_index=True), pd.concat(top3, ignore_index=True)


def topsis(regions: pd.DataFrame, weights: np.ndarray | None = None) -> pd.DataFrame:
    """Compute TOPSIS score for Vietnamese regions."""

    weights = normalize_topsis_weights(weights if weights is not None else TOPSIS_EXPERT_WEIGHTS)
    x = regions[TOPSIS_CRITERIA].to_numpy(dtype=float)
    denom = np.sqrt((x**2).sum(axis=0))
    denom[denom == 0] = 1.0
    r = x / denom
    v = r * weights
    ideal = np.where(TOPSIS_BENEFIT, v.max(axis=0), v.min(axis=0))
    anti = np.where(TOPSIS_BENEFIT, v.min(axis=0), v.max(axis=0))
    s_ideal = np.sqrt(((v - ideal) ** 2).sum(axis=1))
    s_anti = np.sqrt(((v - anti) ** 2).sum(axis=1))
    score = s_anti / (s_ideal + s_anti + 1e-12)
    out = regions.copy()
    out["topsis_score"] = score
    out["topsis_rank"] = out["topsis_score"].rank(ascending=False, method="min").astype(int)
    return out.sort_values("topsis_score", ascending=False).reset_index(drop=True)


def entropy_weights(regions: pd.DataFrame) -> pd.Series:
    """Calculate entropy weights, transforming the Gini cost criterion first."""

    x = regions[TOPSIS_CRITERIA].astype(float).copy()
    for criterion, benefit in zip(TOPSIS_CRITERIA, TOPSIS_BENEFIT):
        x[criterion] = _minmax(x[criterion], reverse=not bool(benefit)) + 1e-9
    p = x.to_numpy(dtype=float)
    p = p / p.sum(axis=0, keepdims=True)
    k = 1.0 / np.log(len(x))
    e = -k * np.sum(p * np.log(p + 1e-12), axis=0)
    d = 1.0 - e
    weights = d / d.sum()
    return pd.Series(weights, index=TOPSIS_CRITERIA, name="entropy_weight")


def compare_topsis_weights(regions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return expert TOPSIS, entropy TOPSIS and a merged comparison table."""

    expert = topsis(regions, TOPSIS_EXPERT_WEIGHTS)
    ew = entropy_weights(regions).to_numpy(dtype=float)
    entropy = topsis(regions, ew)
    comparison = expert[["region_name_vi", "topsis_score", "topsis_rank"]].merge(
        entropy[["region_name_vi", "topsis_score", "topsis_rank"]],
        on="region_name_vi",
        suffixes=("_expert", "_entropy"),
    )
    comparison["rank_change"] = comparison["topsis_rank_entropy"] - comparison["topsis_rank_expert"]
    return comparison.sort_values("topsis_rank_expert"), entropy_weights(regions).reset_index().rename(columns={"index": "criterion"})


def scikit_criteria_topsis(regions: pd.DataFrame, weights: np.ndarray | None = None) -> pd.DataFrame:
    """Run TOPSIS through scikit-criteria when available, with a numpy fallback.

    Exercise 6 allows implementing TOPSIS from scratch, but the course overview
    lists ``scikit-criteria`` for Bài 4-6. This helper uses that library if it
    is installed and reports the backend explicitly.
    """

    weights = normalize_topsis_weights(weights if weights is not None else TOPSIS_EXPERT_WEIGHTS)
    try:
        from skcriteria import mkdm

        try:
            from skcriteria.agg import topsis as sk_topsis
        except ImportError:  # pragma: no cover - compatibility with older releases.
            from skcriteria.agg import similarity as sk_topsis

        matrix = regions[TOPSIS_CRITERIA].to_numpy(dtype=float).copy()
        cost_cols = np.where(~TOPSIS_BENEFIT)[0]
        if len(cost_cols):
            matrix[:, cost_cols] = matrix[:, cost_cols].max(axis=0) + matrix[:, cost_cols].min(axis=0) - matrix[:, cost_cols]
        dm = mkdm(
            matrix,
            objectives=[max] * len(TOPSIS_CRITERIA),
            weights=weights,
            alternatives=regions["region_name_vi"].tolist(),
            criteria=TOPSIS_CRITERIA,
        )
        result = sk_topsis.TOPSIS().evaluate(dm)
        score = np.asarray(result.e_.similarity, dtype=float)
        out = regions.copy()
        out["topsis_score"] = score
        out["topsis_rank"] = pd.Series(score).rank(ascending=False, method="min").astype(int).to_numpy()
        out["rank"] = out["topsis_rank"]
        out["backend"] = "scikit-criteria"
        return out.sort_values("topsis_score", ascending=False).reset_index(drop=True)
    except Exception as exc:
        if os.getenv("AIDEOM_STRICT_SOLVERS") == "1":
            raise
        out = topsis(regions, weights)
        out["rank"] = out["topsis_rank"]
        out["backend"] = f"numpy fallback: {type(exc).__name__}"
        return out


def topsis_ai_weight_sensitivity(
    regions: pd.DataFrame,
    values: list[float] | None = None,
    base_weights: np.ndarray | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Vary the TOPSIS AI-readiness weight.

    This implements exercise 6.4.3. The AI criterion is
    ``ai_readiness_0_100``; all other expert weights are rescaled to keep the
    weight vector summing to one.
    """

    if values is None:
        values = [round(v, 2) for v in np.arange(0.10, 0.401, 0.05)]
    rows = []
    top_rows = []
    for weight_ai in values:
        weights = rescale_topsis_ai_weight(weight_ai, base_weights)
        ranked = topsis(regions, weights)
        for _, row in ranked.iterrows():
            output = {
                "ai_weight": float(weight_ai),
                "region_name_vi": row["region_name_vi"],
                "topsis_score": row["topsis_score"],
                "rank": row["topsis_rank"],
            }
            for criterion, criterion_weight in zip(TOPSIS_CRITERIA, weights):
                output[f"w_{criterion}"] = float(criterion_weight)
            rows.append(output)
        for position, (_, row) in enumerate(ranked.head(3).iterrows(), start=1):
            top_rows.append({"ai_weight": weight_ai, "top_position": position, "region_name_vi": row["region_name_vi"]})
    sensitivity = pd.DataFrame(rows)
    top3 = pd.DataFrame(top_rows)
    stability = (
        top3.groupby("region_name_vi", as_index=False)
        .agg(top3_count=("ai_weight", "count"), best_position=("top_position", "min"))
        .sort_values(["top3_count", "best_position"], ascending=[False, True])
    )
    return sensitivity, stability


def ahp_topsis(regions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run a simple AHP-derived TOPSIS comparison for exercise 6.4.4.

    A consistent pairwise matrix is built from the expert weights. This keeps
    the AHP example transparent and reproducible while still exposing the
    eigenvector and consistency-ratio calculations students are expected to
    understand.
    """

    pairwise = TOPSIS_EXPERT_WEIGHTS[:, None] / TOPSIS_EXPERT_WEIGHTS[None, :]
    eigenvalues, eigenvectors = np.linalg.eig(pairwise)
    max_idx = int(np.argmax(eigenvalues.real))
    weights = np.abs(eigenvectors[:, max_idx].real)
    weights = weights / weights.sum()
    n = len(weights)
    lambda_max = float(eigenvalues[max_idx].real)
    ci = (lambda_max - n) / (n - 1)
    random_index = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41}[n]
    cr = ci / random_index if random_index else 0.0
    weight_table = pd.DataFrame(
        {
            "criterion": TOPSIS_CRITERIA,
            "expert_weight": TOPSIS_EXPERT_WEIGHTS,
            "ahp_weight": weights,
            "consistency_ratio": cr,
        }
    )
    return topsis(regions, weights), weight_table
