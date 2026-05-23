"""M2 digital-readiness module for AIDEOM-VN.

The module contains the standalone entry point for sector priority and regional
TOPSIS readiness analysis required by exercise 12.
"""

from __future__ import annotations

import pandas as pd

from .readiness import ahp_topsis, compare_topsis_weights, policy_weight_comparison, sector_priority, topsis, topsis_ai_weight_sensitivity


def run_m2(sectors: pd.DataFrame, regions: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Run sector priority, policy-weight comparison and TOPSIS rankings."""

    sector_rank = sector_priority(sectors)
    policy_rank, policy_top3 = policy_weight_comparison(sectors)
    region_rank = topsis(regions)
    topsis_compare, entropy_weights = compare_topsis_weights(regions)
    topsis_sensitivity, top3_stability = topsis_ai_weight_sensitivity(regions)
    ahp_rank, ahp_weights = ahp_topsis(regions)
    return {
        "sector_rank": sector_rank,
        "policy_rank": policy_rank,
        "policy_top3": policy_top3,
        "region_rank": region_rank,
        "topsis_compare": topsis_compare,
        "entropy_weights": entropy_weights,
        "topsis_sensitivity": topsis_sensitivity,
        "top3_stability": top3_stability,
        "ahp_rank": ahp_rank,
        "ahp_weights": ahp_weights,
    }
