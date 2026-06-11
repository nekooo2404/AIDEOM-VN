from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from aideom_vn.allocation import (
    compare_region_solvers,
    fairness_cost_comparison,
    project_selection_cases,
    region_time_allocation_plan,
    solve_project_selection,
    solve_region_allocation_cvxpy,
    solve_region_allocation_pulp,
)
from aideom_vn.data_loader import load_macro, load_priorities, load_regions, load_sectors, load_vietnam_geojson
from aideom_vn.dynamic import INITIAL_STATE, bellman_dynamic_program, compare_dynamic_strategies, dynamic_path_diagnostics, shock_adjustment_analysis
from aideom_vn.labor import labor_markov_chain, manufacturing_threshold_at_max_ai, solve_labor_allocation
from aideom_vn.m1_forecast import run_m1
from aideom_vn.m2_readiness import run_m2
from aideom_vn.m3_allocation import run_m3
from aideom_vn.m4_labor import run_m4
from aideom_vn.m5_risk import run_m5
from aideom_vn.production import fitted_output, forecast_2030, scenario_comparison, var_extension_forecast
from aideom_vn.readiness import TOPSIS_CRITERIA, ahp_topsis, policy_weight_comparison, scikit_criteria_topsis, sector_priority, topsis, topsis_ai_weight_sensitivity
from aideom_vn.risk import (
    deterministic_scenario_solutions,
    expected_value_solution,
    pareto_opportunity_cost,
    robust_regret_solution,
    solve_nsga2_pareto,
    solve_stochastic_program,
)
from aideom_vn.rl_policy import ACTION_ALLOCATIONS, VietnamEconomyEnv, dqn_extension_baseline, evaluate_fixed_policy, evaluate_q_policy, evaluate_random_policy, policy_for_states, train_q_learning
from aideom_vn.scenario import integrated_scenario_summary, readiness_map_table, rl_policy_summary, rubric_policy_summary
from aideom_vn.simple_lp import budget_sensitivity_cases, human_capital_priority_case, solve_simple_budget, solve_simple_budget_pulp


def test_data_loaders_have_expected_shapes() -> None:
    assert len(load_macro()) == 6
    assert len(load_sectors()) == 10
    assert len(load_regions()) == 6
    assert len(load_priorities()) >= 7
    assert len(load_vietnam_geojson()["features"]) >= 1


def test_cobb_douglas_fit_and_forecast() -> None:
    macro = load_macro()
    fit, mape = fitted_output(macro)
    forecast = forecast_2030(macro)
    var_forecast, var_metadata = var_extension_forecast(macro)
    assert len(fit) == 6
    assert 0 <= mape < 10
    assert int(forecast.iloc[-1]["year"]) == 2030
    assert int(var_forecast.iloc[-1]["year"]) == 2030
    assert "LSTM" in var_metadata.iloc[0]["lstm_status"]
    assert forecast.iloc[-1]["GDP_trillion_VND"] > macro.iloc[-1]["GDP_trillion_VND"]
    _paths, summary = scenario_comparison(macro)
    assert {"S1", "S3", "S5"}.issubset(set(summary["scenario"]))
    assert "CAGR_2025_2030_pct" in summary.columns


def test_readiness_rankings() -> None:
    sectors = load_sectors()
    regions = load_regions()
    priority = sector_priority(sectors)
    region_rank = topsis(regions)
    rankings, top3 = policy_weight_comparison(sectors)
    topsis_sensitivity, top3_stability = topsis_ai_weight_sensitivity(regions)
    ahp_rank, ahp_weights = ahp_topsis(regions)
    sk_rank = scikit_criteria_topsis(regions)
    assert priority.iloc[0]["priority_score"] >= priority.iloc[-1]["priority_score"]
    manufacturing_productivity = priority.loc[priority["sector_name_en"] == "Manufacturing", "productivity_million_VND_per_worker"].iloc[0]
    assert 240.0 < manufacturing_productivity < 242.5
    assert region_rank.iloc[0]["topsis_score"] >= region_rank.iloc[-1]["topsis_score"]
    assert set(rankings["profile"]) == {"Định hướng tăng trưởng", "Định hướng bao trùm"}
    assert len(top3) == 6
    assert set(topsis_sensitivity["ai_weight"]) == {round(v / 100, 2) for v in range(10, 41, 5)}
    weight_columns = [f"w_{criterion}" for criterion in TOPSIS_CRITERIA]
    assert set(weight_columns).issubset(topsis_sensitivity.columns)
    assert topsis_sensitivity.groupby("ai_weight")[weight_columns].first().sum(axis=1).sub(1.0).abs().max() < 1e-9
    assert not top3_stability.empty
    assert not ahp_rank.empty
    assert ahp_weights["ahp_weight"].sum() > 0.999
    assert not sk_rank.empty
    assert "backend" in sk_rank.columns
    assert {"rank", "topsis_rank"}.issubset(sk_rank.columns)


def test_region_allocation_and_project_selection() -> None:
    regions = load_regions()
    solved = solve_region_allocation_pulp(regions)
    assert solved["success"]
    assert solved["allocation"]["amount_trillion_VND"].sum() <= 50000.01
    assert solved["fairness_form"] in {"C5 hard", "C5 soft fallback", "C5 soft with slack"}
    hard_c5 = solve_region_allocation_pulp(regions, relax_fairness=False)
    assert not hard_c5["success"] or hard_c5["fairness"]["fairness_shortfall"].sum() <= 1e-6
    cvxpy_solved = solve_region_allocation_cvxpy(regions)
    assert cvxpy_solved["success"]
    solver_compare = compare_region_solvers(regions)
    assert solver_compare["success"].all()
    fairness_cost = fairness_cost_comparison(regions)
    assert set(fairness_cost["model"]) == {"With C5 fairness", "Without C5 fairness"}
    assert fairness_cost["economic_cost_vs_no_fairness"].iloc[0] >= -1e-6
    region_time = region_time_allocation_plan(regions)
    assert region_time["year"].nunique() == 10
    selected, summary = solve_project_selection()
    assert summary["feasible"]
    assert 7 <= summary["selected_count"] <= 11
    assert selected["cost_total"].sum() <= 80000
    selected_forced, summary_forced = solve_project_selection(require_redundant_centers=True)
    assert summary_forced["feasible"]
    assert {"P1", "P2"}.issubset(set(selected_forced["code"]))
    cases = project_selection_cases()
    assert {"Budget 100k", "Require P1+P2"}.issubset(set(cases["case"]))


def test_labor_and_stochastic_models() -> None:
    labor, labor_summary = solve_labor_allocation(load_sectors(), max_displaced_share=0.05)
    assert labor_summary["success"]
    assert labor_summary["solver"] == "PuLP/CBC"
    assert labor_summary["total_net_jobs"] > 0
    markov_paths, transition = labor_markov_chain(labor)
    assert not markov_paths.empty
    assert not transition.empty
    max_ai_threshold = manufacturing_threshold_at_max_ai(6500.0)
    assert max_ai_threshold["x_AI_trillion_VND"] == 6500.0
    first_stage, recourse, sp_summary = solve_stochastic_program(penalty_rate=0.15)
    assert sp_summary["success"]
    assert not first_stage.empty
    assert not recourse.empty
    assert "over_reserve" in recourse.columns
    assert sp_summary["expected_penalty_cost"] >= 0
    penalized = solve_stochastic_program(penalty_rate=1.0)[2]
    unpenalized = solve_stochastic_program(penalty_rate=0.0)[2]
    assert penalized["objective"] <= unpenalized["objective"] + 1e-6
    deterministic = deterministic_scenario_solutions()
    ev = expected_value_solution()
    regret = robust_regret_solution(grid_step=10000.0)
    assert len(deterministic) >= 3
    assert ev["objective_under_uncertainty"] > 0
    assert not regret.empty


def test_nsga2_pareto_model() -> None:
    all_solutions, pareto, allocations = solve_nsga2_pareto(pop_size=20, n_gen=10, seed=3)
    assert not all_solutions.empty
    assert not pareto.empty
    assert not allocations.empty
    assert "compromise_score" in pareto.columns
    assert int(pareto.iloc[0]["n_variables"]) == 24
    assert {"fairness_shortfall", "c5_max_violation", "c5_mode"}.issubset(pareto.columns)
    assert {"solution", "region_code", "item", "item_label", "amount", "digital_after", "c5_shortfall"}.issubset(allocations.columns)
    assert allocations.groupby("solution").size().eq(24).all()
    assert pareto["method"].str.contains("NSGA-II").all()
    opportunity = pareto_opportunity_cost(pareto)
    assert {"growth_gain", "inclusion_loss_region_gini", "environment_loss_emission"}.issubset(set(opportunity["metric"]))


def test_bai12_standalone_m1_to_m5_modules() -> None:
    macro = load_macro()
    sectors = load_sectors()
    regions = load_regions()
    m1 = run_m1(macro)
    m2 = run_m2(sectors, regions)
    m3 = run_m3(regions)
    m4 = run_m4(sectors)
    m5 = run_m5(pop_size=20, n_gen=10)
    assert m1["mape"] < 10
    assert not m1["var_forecast"].empty
    assert not m1["var_metadata"].empty
    assert not m2["sector_rank"].empty
    assert not m2["topsis_sensitivity"].empty
    assert not m2["ahp_rank"].empty
    assert m3["regional"]["success"]
    assert not m3["region_time"].empty
    assert m4["summary"]["success"]
    assert not m4["markov_paths"].empty
    assert not m5["pareto"].empty
    assert not m5["pareto_allocations"].empty


def test_bai12_dashboard_rubric_outputs() -> None:
    macro = load_macro()
    sectors = load_sectors()
    regions = load_regions()
    paths, summary, s5_shares = integrated_scenario_summary(macro, sectors, regions)
    map_ready = readiness_map_table(regions)
    rubric = rubric_policy_summary(macro, sectors, regions)
    rl_policy, rl_compare = rl_policy_summary(episodes=50, seed=7)
    assert {"S1", "S2", "S3", "S4", "S5"} == set(summary["scenario"])
    assert len(paths) > len(summary)
    assert abs(sum(s5_shares) - 1.0) < 1e-6
    assert {"lat", "lon", "digital_ai_readiness_score", "readiness_gap"}.issubset(map_ready.columns)
    assert len(map_ready) == 6
    assert load_vietnam_geojson()["features"][0]["properties"]["NAME"] == "Vietnam"
    assert set(rubric["rubric_label"]) == {"Cơ sở", "AI-Centric", "Cân bằng vùng", "Xanh hóa", "Khủng hoảng"}
    assert rubric["GDP_2030_trillion_VND"].gt(0).all()
    assert "net_jobs_model" in summary.columns
    assert "net_jobs_proxy" not in summary.columns
    assert summary["labor_model_success"].all()
    assert {"ai_budget_used_model", "h_budget_used_model"}.issubset(summary.columns)
    assert not rl_policy.empty
    assert {"π* Q-learning", "a1 Cân bằng", "a3 AI dẫn dắt"}.issubset(set(rl_compare["policy"]))


def test_q_learning_and_missing_exercises() -> None:
    env = VietnamEconomyEnv(seed=7)
    obs, _ = env.reset()
    next_obs, reward, terminated, truncated, info = env.step(1)
    assert obs.shape == (4,)
    assert next_obs.shape == (4,)
    assert isinstance(reward, float)
    assert np.allclose(ACTION_ALLOCATIONS[1], np.array([0.40, 0.25, 0.15, 0.20]))
    assert {"Y", "K", "D", "AI", "H", "delta_gdp", "unemployment_change", "cyber_risk", "emission", "reward"}.issubset(info)
    assert info["K"] == 27900.0
    assert info["D"] == 25.5
    assert info["AI"] == 79.5
    assert info["H"] == 36.0
    assert reward == info["reward"]
    assert not (terminated and truncated)
    q, curve = train_q_learning(episodes=50, seed=7)
    q_repeat, curve_repeat = train_q_learning(episodes=50, seed=7)
    assert np.allclose(q, q_repeat)
    assert curve["total_reward"].equals(curve_repeat["total_reward"])
    assert curve.iloc[0]["epsilon"] == 1.0
    assert 0.99 < curve.iloc[-1]["epsilon"] < 1.0
    assert curve["total_reward"].mean() < -10.0
    policy = policy_for_states(q)
    assert len(policy) == 5
    lp, lp_summary = solve_simple_budget()
    lp_pulp, duals, lp_pulp_summary = solve_simple_budget_pulp()
    assert lp_summary["success"]
    assert len(lp) == 4
    assert lp["item"].tolist() == ["I", "AI", "H", "R&D"]
    assert lp_pulp_summary["success"]
    assert len(lp_pulp) == 4
    assert not duals.empty
    exact_budget_cases = budget_sensitivity_cases()
    assert exact_budget_cases["budget_B_trillion_VND"].tolist() == [100.0, 120.0, 140.0]
    assert "x_AI" in exact_budget_cases.columns
    assert "x_D" not in exact_budget_cases.columns
    human_priority = human_capital_priority_case()
    assert human_priority.loc[human_priority["case"] == "Priority x3 >= 30", "feasible"].iloc[0]
    assert human_priority.loc[human_priority["case"] == "Priority x3 >= 30", "x_H"].iloc[0] >= 30.0
    paths, summary = compare_dynamic_strategies(load_macro())
    assert not paths.empty
    assert "slsqp_optimal" in set(summary["strategy"])
    assert "bellman_dp" in set(summary["strategy"])
    slsqp_path = paths[paths["strategy"] == "slsqp_optimal"]
    assert len(slsqp_path) == 10
    assert set(["Y", "C", "K", "D", "AI", "H", "I_K", "I_D", "I_AI", "I_H"]).issubset(slsqp_path.columns)
    assert np.allclose(slsqp_path[["I_K", "I_D", "I_AI", "I_H"]].sum(axis=1), slsqp_path["Y"] * slsqp_path["investment_rate"])
    diagnostics = dynamic_path_diagnostics(slsqp_path)
    assert diagnostics["investment_nonnegative"]
    assert diagnostics["tfp_formula_ok"]
    assert diagnostics["terminal_K_ok"]
    assert slsqp_path.iloc[-1]["K"] >= INITIAL_STATE["K"]
    bellman_path, bellman_summary = bellman_dynamic_program(load_macro())
    assert len(bellman_path) == 10
    assert bellman_summary["bellman_grid_states"] > 0
    adjustment = shock_adjustment_analysis(load_macro())
    assert {"I_K", "I_D", "I_AI", "I_H"}.issubset(set(adjustment["variable"]))
    q_reward = evaluate_q_policy(q, episodes=5)
    assert np.isfinite(q_reward)
    assert q_reward > evaluate_fixed_policy(3, episodes=5)
    assert np.isfinite(evaluate_random_policy(episodes=5))
    dqn = dqn_extension_baseline(total_timesteps=1)
    assert "available" in dqn
    assert "importlib' has no attribute 'metadata" not in str(dqn.get("status", ""))
    if not dqn["available"]:
        assert dqn["mean_reward"] is None
