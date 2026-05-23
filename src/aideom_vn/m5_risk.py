"""M5 risk and uncertainty module for AIDEOM-VN.

The module exposes NSGA-II/Pareto and stochastic-programming outputs required
by exercise 12.
"""

from __future__ import annotations

import pandas as pd

from .risk import deterministic_scenario_solutions, expected_value_solution, robust_regret_solution, solve_nsga2_pareto, solve_stochastic_program


def run_m5(pop_size: int = 40, n_gen: int = 20) -> dict[str, pd.DataFrame | dict[str, float | bool | str]]:
    """Run Pareto search, stochastic program, EV and robust-regret analysis."""

    all_solutions, pareto, allocations = solve_nsga2_pareto(pop_size=pop_size, n_gen=n_gen)
    first_stage, recourse, stochastic_summary = solve_stochastic_program()
    deterministic = deterministic_scenario_solutions()
    ev = expected_value_solution()
    regret = robust_regret_solution(grid_step=10000.0)
    return {
        "all_solutions": all_solutions,
        "pareto": pareto,
        "pareto_allocations": allocations,
        "first_stage": first_stage,
        "recourse": recourse,
        "stochastic_summary": stochastic_summary,
        "deterministic": deterministic,
        "expected_value": ev,
        "robust_regret": regret,
    }
