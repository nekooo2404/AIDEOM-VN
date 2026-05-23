"""M3 allocation module for AIDEOM-VN.

This standalone module groups the regional LP and project MIP models for
exercise 12. PuLP/CBC is the assignment-facing implementation, with CVXPY and
SciPy available for comparison.
"""

from __future__ import annotations

import pandas as pd

from .allocation import compare_region_solvers, project_selection_cases, region_time_allocation_plan, solve_project_selection, solve_region_allocation_pulp


def run_m3(regions: pd.DataFrame, budget: float = 50000.0) -> dict[str, object]:
    """Run the M3 allocation LP and project-selection MIP."""

    regional = solve_region_allocation_pulp(regions, budget=budget)
    solver_compare = compare_region_solvers(regions, budget=budget)
    projects, project_summary = solve_project_selection()
    cases = project_selection_cases()
    region_time = region_time_allocation_plan(regions, annual_budget=budget)
    return {"regional": regional, "solver_compare": solver_compare, "projects": projects, "project_summary": project_summary, "cases": cases, "region_time": region_time}
