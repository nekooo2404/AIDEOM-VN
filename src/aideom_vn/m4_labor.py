"""M4 labor-impact module for AIDEOM-VN.

This module provides the standalone labor allocation and vulnerable-worker flow
analysis used in exercise 12.
"""

from __future__ import annotations

import pandas as pd

from .labor import labor_markov_chain, solve_labor_allocation, vulnerable_labor_flows


def run_m4(sectors: pd.DataFrame, max_displaced_share: float | None = 0.05) -> dict[str, pd.DataFrame | dict[str, float | bool | str]]:
    """Run NetJob optimization and produce Sankey-ready vulnerable flows."""

    labor, summary = solve_labor_allocation(sectors, max_displaced_share=max_displaced_share)
    flows = vulnerable_labor_flows(labor)
    markov_paths, transition = labor_markov_chain(labor)
    return {"labor": labor, "summary": summary, "vulnerable_flows": flows, "markov_paths": markov_paths, "transition_matrix": transition}
