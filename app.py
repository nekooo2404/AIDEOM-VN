from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from aideom_vn.allocation import (
    compare_region_solvers,
    fairness_cost_comparison,
    project_selection_cases,
    project_table,
    region_time_allocation_plan,
    solve_project_selection,
    solve_region_allocation_pulp,
)
from aideom_vn.data_loader import load_macro, load_priorities, load_regions, load_sectors, load_vietnam_geojson, validate_data
from aideom_vn.dynamic import bellman_dynamic_program, compare_dynamic_strategies, shock_adjustment_analysis
from aideom_vn.labor import labor_markov_chain, manufacturing_retraining_threshold, manufacturing_threshold_at_max_ai, solve_labor_allocation, vulnerable_labor_flows
from aideom_vn.production import estimate_tfp, fitted_output, forecast_2030, growth_decomposition, var_extension_forecast
from aideom_vn.readiness import (
    SECTOR_PRIORITY_WEIGHTS,
    ai_weight_sensitivity,
    ahp_topsis,
    compare_topsis_weights,
    policy_weight_comparison,
    scikit_criteria_topsis,
    sector_priority,
    topsis,
    topsis_ai_weight_sensitivity,
)
from aideom_vn.risk import (
    deterministic_scenario_solutions,
    expected_value_solution,
    pareto_opportunity_cost,
    robust_regret_solution,
    solve_nsga2_pareto,
    solve_stochastic_program,
)
from aideom_vn.rl_policy import dqn_extension_baseline, evaluate_fixed_policy, evaluate_q_policy, evaluate_random_policy, policy_for_states, train_q_learning
from aideom_vn.scenario import integrated_scenario_summary, readiness_map_table, rl_policy_summary, rubric_policy_summary, rubric_scenario_mapping
from aideom_vn.simple_lp import budget_curve, budget_sensitivity_cases, human_capital_priority_case, solve_simple_budget, solve_simple_budget_pulp


st.set_page_config(page_title="VN AIDEOM-VN", page_icon="VN", layout="wide", initial_sidebar_state="expanded")

PLOT_TEMPLATE = "plotly_dark"
ACCENT = "#ff4f7a"
BG = "#0b1024"
PANEL = "#111a2e"
TEXT_MUTED = "#a6adbb"


def inject_css() -> None:
    st.markdown(
        f"""
        <style>
          :root {{
            --accent: {ACCENT};
            --bg: {BG};
            --panel: {PANEL};
            --muted: {TEXT_MUTED};
          }}
          .stApp {{
            background: var(--bg);
            color: #f8fafc;
          }}
          [data-testid="stHeader"] {{
            background: rgba(11,16,36,0);
          }}
          [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #151e33 0%, #101827 100%);
            border-right: 1px solid rgba(148,163,184,0.18);
          }}
          [data-testid="stSidebar"] * {{
            color: #eef2ff;
          }}
          .block-container {{
            padding-top: 3.0rem;
            max-width: 1420px;
          }}
          h1, h2, h3 {{
            letter-spacing: 0;
          }}
          h1 {{
            font-size: 2.8rem;
            font-weight: 850;
            margin-bottom: 0.2rem;
          }}
          h2 {{
            font-size: 1.75rem;
            font-weight: 820;
            margin-top: 1.6rem;
          }}
          .hero-subtitle {{
            font-size: 1.55rem;
            font-style: italic;
            font-weight: 750;
            margin: 1.2rem 0 1rem 0;
          }}
          .muted {{
            color: var(--muted);
          }}
          .metric-label {{
            color: #f8fafc;
            font-size: 0.95rem;
            font-weight: 650;
          }}
          .metric-value {{
            color: var(--accent);
            font-size: 2.35rem;
            line-height: 1.05;
            font-weight: 850;
            margin-top: 0.35rem;
          }}
          .pill {{
            display: inline-block;
            background: rgba(21,128,61,0.28);
            color: #7df5a5;
            border: 1px solid rgba(74,222,128,0.22);
            border-radius: 999px;
            padding: 0.25rem 0.55rem;
            margin-top: 0.5rem;
            font-weight: 700;
            font-size: 0.9rem;
          }}
          .section-rule {{
            border: 0;
            border-top: 1px solid rgba(148,163,184,0.22);
            margin: 2.5rem 0 2.0rem 0;
          }}
          .panel {{
            background: rgba(17, 26, 46, 0.72);
            border: 1px solid rgba(148,163,184,0.22);
            border-radius: 8px;
            padding: 1rem 1.15rem;
          }}
          div[data-testid="stMetric"] {{
            background: transparent;
            border: 0;
            padding: 0;
          }}
          div[data-testid="stMetricValue"] {{
            color: var(--accent);
            font-weight: 850;
          }}
          div[data-testid="stMetricLabel"] {{
            color: #f8fafc;
          }}
          .stButton > button {{
            background: linear-gradient(135deg, #ff3f78 0%, #6d28d9 100%);
            color: white;
            border: 0;
            border-radius: 999px;
            padding: 0.55rem 1.35rem;
            font-weight: 750;
          }}
          .stTabs [data-baseweb="tab-list"] {{
            gap: 0;
            border-bottom: 1px solid rgba(148,163,184,0.25);
          }}
          .stTabs [data-baseweb="tab"] {{
            background: rgba(17,24,39,0.76);
            border: 1px solid rgba(148,163,184,0.14);
            border-bottom: 0;
            padding: 0.5rem 0.9rem;
            color: #dbeafe;
          }}
          .stTabs [aria-selected="true"] {{
            background: linear-gradient(135deg, #ff3f78 0%, #7c3aed 100%) !important;
            color: white !important;
          }}
          [data-testid="stDataFrame"] {{
            border: 1px solid rgba(148,163,184,0.18);
            border-radius: 8px;
          }}
          .coverage-table td, .coverage-table th {{
            border-bottom: 1px solid rgba(148,163,184,0.18);
            padding: 0.55rem 0.7rem;
          }}
          .coverage-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.95rem;
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data
def load_all() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    return load_macro(), load_sectors(), load_regions(), load_priorities(), validate_data(), load_vietnam_geojson()


@st.cache_data
def cached_pareto(pop_size: int = 100, n_gen: int = 200) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return solve_nsga2_pareto(pop_size=pop_size, n_gen=n_gen)


@st.cache_data
def cached_q_learning(episodes: int = 10000) -> tuple[np.ndarray, pd.DataFrame, pd.DataFrame]:
    q, curve = train_q_learning(episodes=episodes)
    return q, curve, policy_for_states(q)


@st.cache_data
def cached_bai12_rl_summary(episodes: int = 1000) -> tuple[pd.DataFrame, pd.DataFrame]:
    return rl_policy_summary(episodes=episodes)


@st.cache_data
def cached_dqn(total_timesteps: int = 1500) -> dict[str, float | bool | str]:
    return dqn_extension_baseline(total_timesteps=total_timesteps)


def fig_layout(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig.update_layout(
        template=PLOT_TEMPLATE,
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color="#f8fafc"),
        margin=dict(l=20, r=20, t=55, b=35),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    if height:
        fig.update_layout(height=height)
    return fig


def metric_row(items: list[tuple[str, str, str | None]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value, delta) in zip(cols, items):
        with col:
            st.markdown(f"<div class='metric-label'>{label}</div>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-value'>{value}</div>", unsafe_allow_html=True)
            if delta:
                st.markdown(f"<span class='pill'>↑ {delta}</span>", unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None) -> None:
    st.markdown(f"## {title}")
    if subtitle:
        st.markdown(f"<div class='muted'>{subtitle}</div>", unsafe_allow_html=True)


def home_page(macro: pd.DataFrame, sectors: pd.DataFrame, regions: pd.DataFrame) -> None:
    latest = macro.iloc[-1]
    st.markdown("# VN AIDEOM-VN")
    st.markdown("<div class='hero-subtitle'>AI-Driven Decision Optimization Model for Vietnam</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='muted'>Web app giải 12 bài toán mô hình ra quyết định phát triển kinh tế Việt Nam trong kỉ nguyên AI, dùng dữ liệu thực 2020-2025.</div>",
        unsafe_allow_html=True,
    )
    st.write("")
    metric_row(
        [
            ("GDP 2025", f"{latest['GDP_billion_USD']:,.1f} tỷ USD".replace(".", ","), f"{latest['GDP_growth_pct']:.2f}%"),
            ("Kinh tế số / GDP", f"≈{latest['digital_economy_share_GDP_pct']:.1f}%", "+1,2 đpt"),
            ("FDI giải ngân 2025", f"{latest['FDI_disbursed_billion_USD']:.1f} tỷ USD".replace(".", ","), "+8,9%"),
            ("GDP/người 2025", f"{latest['GDP_per_capita_USD']:,.0f} USD".replace(",", "."), "+6,9%"),
        ]
    )
    st.markdown("<hr class='section-rule'>", unsafe_allow_html=True)
    st.markdown("## 12 bài toán theo 4 cấp độ")
    groups = [
        ("🟢 Cấp độ DỄ — Làm quen mô hình", [("Bài 1", "Hàm sản xuất Cobb-Douglas mở rộng + AI — Growth accounting, dự báo GDP 2030"), ("Bài 2", "LP phân bổ ngân sách 4 hạng mục — PuLP/CBC, dual values, shadow price"), ("Bài 3", "Chỉ số ưu tiên 10 ngành — Min-max norm, weighted scoring, sensitivity")]),
        ("🟡 Cấp độ TRUNG BÌNH — Tối ưu cổ điển", [("Bài 4", "LP ngành-vùng — PuLP/CBC, CVXPY và SciPy cross-check"), ("Bài 5", "MIP chọn 15 dự án chuyển đổi số bằng PuLP/CBC"), ("Bài 6", "TOPSIS 6 vùng — trọng số chuyên gia và entropy")]),
        ("🟠 Cấp độ KHÁ KHÓ — Đa mục tiêu và động", [("Bài 7", "pymoo NSGA-II — tăng trưởng, bao trùm, môi trường, an ninh"), ("Bài 8", "Động 2026-2035 — mô phỏng và SLSQP tối ưu"), ("Bài 9", "Lao động & AI — NetJob, đào tạo lại, nhóm dễ tổn thương")]),
        ("🔴 Cấp độ KHÓ — Bất định và thích nghi", [("Bài 10", "Pyomo stochastic programming — deterministic, EV, SP, VSS, EVPI, regret"), ("Bài 11", "Q-learning RL trên gymnasium.Env"), ("Bài 12", "AIDEOM tích hợp — M1-M5, 5 kịch bản")]),
    ]
    for title, rows in groups:
        with st.expander(title, expanded=title.startswith("🟢")):
            html = "<table class='coverage-table'>"
            for code, desc in rows:
                html += f"<tr><td style='width:120px'><b>{code}</b></td><td>{desc}</td></tr>"
            html += "</table>"
            st.markdown(html, unsafe_allow_html=True)

    paths, summary, _ = integrated_scenario_summary(macro, sectors, regions)
    fig = px.line(paths, x="year", y="GDP_trillion_VND", color="scenario_name", markers=True, title="Tóm tắt nhanh 5 kịch bản đến 2030")
    fig.update_layout(xaxis_title="", yaxis_title="GDP, nghìn tỷ VND")
    st.plotly_chart(fig_layout(fig, 420), width="stretch")


def bai1(macro: pd.DataFrame) -> None:
    page_header("Bài 1 — Cobb-Douglas + AI", "Ước lượng TFP, fitting MAPE, phân rã tăng trưởng và dự báo GDP 2030.")
    if st.button("Chạy Bài 1"):
        st.toast("Đã chạy Cobb-Douglas")
    tfp = estimate_tfp(macro)
    fit, mape = fitted_output(macro)
    forecast = forecast_2030(macro)
    var_forecast, var_metadata = var_extension_forecast(macro)
    metric_row(
        [
            ("MAPE (Cobb-Douglas)", f"{mape:.2f}%", None),
            ("Ā", f"{tfp['TFP_A'].mean():.4f}", None),
            ("Y 2030 dự báo", f"{forecast.iloc[-1]['GDP_trillion_VND']:,.0f} ng.tỷ", None),
        ]
    )
    fig = px.bar(growth_decomposition(macro).query("component != 'Total'"), x="component", y="annual_log_contribution_pct_point", color="component", title="Phân rã đóng góp tăng trưởng 2020-2025")
    fig.update_layout(xaxis_title="Yếu tố", yaxis_title="Đóng góp, đpt")
    st.plotly_chart(fig_layout(fig, 430), width="stretch")
    c1, c2 = st.columns(2)
    with c1:
        fig = px.line(tfp, x="year", y="TFP_A", markers=True, title="TFP A_t theo năm")
        st.plotly_chart(fig_layout(fig, 350), width="stretch")
    with c2:
        fig = go.Figure()
        fig.add_scatter(x=fit["year"], y=fit["GDP_trillion_VND"], mode="lines+markers", name="Thực tế")
        fig.add_scatter(x=fit["year"], y=fit["GDP_predicted_trillion_VND"], mode="lines+markers", name="Dự báo")
        fig.update_layout(title="GDP thực tế và Cobb-Douglas fitted", xaxis_title="", yaxis_title="Nghìn tỷ VND")
        st.plotly_chart(fig_layout(fig, 350), width="stretch")
    st.dataframe(forecast.style.format("{:,.2f}"), width="stretch", hide_index=True)
    with st.expander("M1 mở rộng — VAR đơn giản và ghi chú LSTM"):
        fig = px.line(
            var_forecast,
            x="year",
            y=["GDP_trillion_VND", "D_digital_share_pct", "AI_digital_firms_thousand", "H_trained_labor_pct"],
            markers=True,
            title="VAR(1) ridge forecast 2026-2030",
        )
        fig.update_layout(xaxis_title="", yaxis_title="Giá trị theo từng biến")
        st.plotly_chart(fig_layout(fig, 420), width="stretch")
        st.dataframe(var_metadata, width="stretch", hide_index=True)
        st.dataframe(var_forecast.style.format("{:,.2f}"), width="stretch", hide_index=True)


def bai2() -> None:
    page_header("Bài 2 — LP ngân sách số", "Phân bổ ngân sách 4 hạng mục bằng PuLP/CBC, có dual values và đường cong Z*(B).")
    c1, c2 = st.columns(2)
    budget = c1.slider("Tổng ngân sách B", 80.0, 140.0, 100.0, 5.0)
    min_h = c2.slider("Sàn nhân lực số x3", 20.0, 50.0, 20.0, 5.0)
    alloc, duals, summary = solve_simple_budget_pulp(budget=budget, min_h=min_h)
    if summary["success"]:
        scipy_alloc, scipy_summary = solve_simple_budget(budget=budget, min_h=min_h)
        metric_row(
            [
                ("Z*", f"{summary['objective']:,.2f}", None),
                ("Ngân sách dùng", f"{summary['budget_used']:,.1f}", None),
                ("Tỷ lệ D + R&D", f"{summary['strategic_share']:.1%}", None),
                ("Shadow price B", f"{summary['shadow_budget']:.2f}", None),
            ]
        )
        fig = px.bar(alloc, x="item_label", y="allocation_trillion_VND", color="beta", title="Phân bổ LP tối ưu")
        fig.update_layout(xaxis_title="", yaxis_title="Nghìn tỷ VND")
        st.plotly_chart(fig_layout(fig, 400), width="stretch")
        curve = budget_curve()
        fig = px.line(curve, x="budget", y="objective", markers=True, title="Đường cong Z*(B)")
        fig.update_layout(xaxis_title="B", yaxis_title="Z*")
        st.plotly_chart(fig_layout(fig, 350), width="stretch")
        st.dataframe(alloc.style.format("{:,.2f}", subset=["allocation_trillion_VND", "minimum_trillion_VND", "beta", "gdp_gain"]), width="stretch", hide_index=True)
        st.markdown("### Câu 2.4.3 — Độ nhạy đúng 3 mốc B = 100, 120, 140")
        b_cases = budget_sensitivity_cases()
        st.dataframe(
            b_cases.style.format(
                {
                    "budget_B_trillion_VND": "{:,.0f}",
                    "objective_Z_star": "{:,.2f}",
                    "delta_vs_B100": "{:,.2f}",
                    "marginal_delta_vs_previous": "{:,.2f}",
                    "shadow_price_budget": "{:,.2f}",
                    "x_I": "{:,.2f}",
                    "x_D": "{:,.2f}",
                    "x_H": "{:,.2f}",
                    "x_R&D": "{:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
        st.markdown("### Câu 2.4.4 — Ưu tiên nhân lực số x3 >= 30")
        h_case = human_capital_priority_case()
        st.dataframe(
            h_case.style.format(
                {
                    "x3_min_human_capital": "{:,.0f}",
                    "objective_Z_star": "{:,.2f}",
                    "delta_Z_vs_base": "{:,.2f}",
                    "budget_used": "{:,.2f}",
                    "x_I": "{:,.2f}",
                    "x_D": "{:,.2f}",
                    "x_H": "{:,.2f}",
                    "x_R&D": "{:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("### Dual values PuLP/CBC")
            st.dataframe(duals.style.format("{:,.4f}", subset=["shadow_price", "slack"]), width="stretch", hide_index=True)
        with c2:
            st.markdown("### Cross-check SciPy HiGHS")
            comparison = pd.DataFrame(
                [
                    {"solver": "PuLP/CBC", "success": summary["success"], "objective": summary["objective"], "shadow_budget": summary["shadow_budget"]},
                    {"solver": "SciPy HiGHS", "success": scipy_summary["success"], "objective": scipy_summary["objective"], "shadow_budget": scipy_summary["shadow_budget"]},
                ]
            )
            st.dataframe(comparison.style.format({"objective": "{:,.4f}", "shadow_budget": "{:,.4f}"}), width="stretch", hide_index=True)
    else:
        st.error(summary["status"])


def bai3(sectors: pd.DataFrame) -> None:
    page_header("Bài 3 — Priority 10 ngành", "Chuẩn hóa min-max, weighted score, độ nhạy AI và so sánh hai bộ trọng số chính sách.")
    ai_weight = st.slider("Trọng số AI readiness", 0.05, 0.40, SECTOR_PRIORITY_WEIGHTS["ai"], 0.05)
    weights = SECTOR_PRIORITY_WEIGHTS.copy()
    other = [k for k in weights if k != "ai"]
    total = sum(weights[k] for k in other)
    for k in other:
        weights[k] = weights[k] * (1 - ai_weight) / total
    weights["ai"] = ai_weight
    ranked = sector_priority(sectors, weights)
    fig = px.bar(ranked, x="priority_score", y="sector_name_vi", orientation="h", color="automation_risk_pct", title="Xếp hạng Priority_i")
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_title="Priority", yaxis_title="")
    st.plotly_chart(fig_layout(fig, 520), width="stretch")
    sens = ai_weight_sensitivity(sectors)
    fig = px.imshow(sens.pivot(index="sector_name_vi", columns="ai_weight", values="rank"), text_auto=True, aspect="auto", color_continuous_scale="RdYlGn_r", title="Heatmap thứ hạng khi thay đổi trọng số AI")
    st.plotly_chart(fig_layout(fig, 520), width="stretch")
    rankings, top3 = policy_weight_comparison(sectors)
    fig = px.bar(top3, x="top_position", y="priority_score", color="sector_name_vi", facet_col="profile", title="Top 3 ngành: trọng số tăng trưởng vs bao trùm")
    fig.update_layout(xaxis_title="Vị trí top", yaxis_title="Priority")
    st.plotly_chart(fig_layout(fig, 420), width="stretch")
    with st.expander("Bảng so sánh đầy đủ hai bộ trọng số"):
        st.dataframe(rankings.sort_values(["profile", "priority_rank"]), width="stretch", hide_index=True)
    st.dataframe(ranked, width="stretch", hide_index=True)


def bai4(regions: pd.DataFrame) -> None:
    page_header("Bài 4 — LP ngành-vùng", "Phân bổ ngân sách số theo 6 vùng và 4 hạng mục bằng PuLP/CBC, so sánh CVXPY và SciPy.")
    budget = st.slider("Ngân sách tổng", 30000, 80000, 50000, 2500)
    result = solve_region_allocation_pulp(regions, budget=float(budget))
    if not result["success"]:
        st.error(result["status"])
        return
    metric_row(
        [
            ("GDP gain", f"{result['gdp_gain']:,.0f}", None),
            ("Tổng slack công bằng", f"{result['fairness']['fairness_shortfall'].sum():.2f}", None),
            ("Vùng nhận cao nhất", result["fairness"].sort_values("region_total", ascending=False).iloc[0]["region_name_vi"], None),
        ]
    )
    fig = px.imshow(result["matrix"], text_auto=".0f", aspect="auto", color_continuous_scale="YlGnBu", title="Heatmap phân bổ tối ưu")
    st.plotly_chart(fig_layout(fig, 480), width="stretch")
    fairness = result["fairness"]
    fairness_numeric = fairness.select_dtypes(include=np.number).columns
    st.dataframe(fairness.style.format("{:,.2f}", subset=fairness_numeric), width="stretch", hide_index=True)
    st.markdown("### So sánh solver")
    solver_compare = compare_region_solvers(regions, budget=float(budget))
    st.dataframe(solver_compare.style.format({"gdp_gain": "{:,.2f}", "fairness_shortfall": "{:,.2f}"}), width="stretch", hide_index=True)
    st.markdown("### Câu 4.4.4 — Chi phí kinh tế của công bằng vùng miền")
    fairness_cost = fairness_cost_comparison(regions, budget=float(budget))
    st.dataframe(
        fairness_cost.style.format(
            {
                "gdp_gain_trillion_VND": "{:,.2f}",
                "economic_cost_vs_no_fairness": "{:,.2f}",
                "total_fairness_shortfall": "{:,.2f}",
                "largest_region_total": "{:,.2f}",
                "smallest_region_total": "{:,.2f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )


def bai5() -> None:
    page_header("Bài 5 — MIP 15 dự án", "Chọn danh mục dự án bằng PuLP/CBC với ràng buộc ngân sách, precedence và an ninh mạng.")
    c1, c2, c3, c4 = st.columns(4)
    budget = c1.slider("Ngân sách 5 năm", 60000, 100000, 80000, 5000)
    early = c2.slider("Ngân sách năm 1-2", 30000, 55000, 40000, 2500)
    risk_adjusted = c3.checkbox("Tối đa hóa NPV kỳ vọng")
    require_p1_p2 = c4.checkbox("Bắt buộc P1 + P2")
    selected, summary = solve_project_selection(float(budget), float(early), risk_adjusted=risk_adjusted, require_redundant_centers=require_p1_p2)
    if summary["feasible"]:
        metric_row(
            [
                ("Mục tiêu", f"{summary['objective']:,.0f}", None),
                ("Chi phí", f"{summary['total_cost']:,.0f}", None),
                ("Số dự án", str(summary["selected_count"]), None),
                ("NPV/Cost", f"{summary['benefit_cost_ratio']:.2f}", None),
            ]
        )
        fig = px.bar(selected, x="code", y="benefit_npv", color="field", title="Các dự án được chọn")
        st.plotly_chart(fig_layout(fig, 420), width="stretch")
        st.dataframe(selected, width="stretch", hide_index=True)
    else:
        st.warning(summary["message"])
    st.markdown("### Case bắt buộc theo đề")
    cases = project_selection_cases()
    st.dataframe(cases.style.format({"objective": "{:,.0f}", "total_cost": "{:,.0f}"}), width="stretch", hide_index=True)
    with st.expander("Danh mục 15 dự án"):
        st.dataframe(project_table(), width="stretch", hide_index=True)


def bai6(regions: pd.DataFrame) -> None:
    page_header("Bài 6 — TOPSIS 6 vùng", "TOPSIS từ numpy, trọng số entropy và độ nhạy w_AI từ 0.10 đến 0.40.")
    ranked = topsis(regions)
    comparison, entropy = compare_topsis_weights(regions)
    sensitivity, stability = topsis_ai_weight_sensitivity(regions)
    ahp_rank, ahp_weights = ahp_topsis(regions)
    sk_rank = scikit_criteria_topsis(regions)
    c1, c2 = st.columns([1.1, 1])
    with c1:
        fig = px.bar(ranked, x="topsis_score", y="region_name_vi", orientation="h", color="ai_readiness_0_100", title="TOPSIS với trọng số chuyên gia")
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_title="C*", yaxis_title="")
        st.plotly_chart(fig_layout(fig, 470), width="stretch")
    with c2:
        st.dataframe(comparison.style.format("{:.3f}", subset=["topsis_score_expert", "topsis_score_entropy"]), width="stretch", hide_index=True)
        st.dataframe(entropy.style.format("{:.3f}", subset=["entropy_weight"]), width="stretch", hide_index=True)
    pivot = sensitivity.pivot(index="region_name_vi", columns="ai_weight", values="rank")
    fig = px.imshow(pivot, text_auto=True, aspect="auto", color_continuous_scale="RdYlGn_r", title="Độ nhạy thứ hạng khi w_AI thay đổi 0.10-0.40")
    st.plotly_chart(fig_layout(fig, 460), width="stretch")
    st.markdown("### Kiểm tra ổn định Top-3")
    st.dataframe(stability, width="stretch", hide_index=True)
    with st.expander("Mở rộng 6.4.4 — AHP đơn giản so sánh với TOPSIS"):
        c1, c2 = st.columns(2)
        with c1:
            st.dataframe(ahp_rank[["region_name_vi", "topsis_score", "topsis_rank"]], width="stretch", hide_index=True)
        with c2:
            st.dataframe(ahp_weights.style.format("{:.4f}", subset=["expert_weight", "ahp_weight", "consistency_ratio"]), width="stretch", hide_index=True)
    with st.expander("Đối chiếu scikit-criteria theo yêu cầu thư viện Bài 4-6"):
        st.caption(f"Backend: {sk_rank['backend'].iloc[0]}")
        st.dataframe(sk_rank[["region_name_vi", "topsis_score", "topsis_rank", "backend"]], width="stretch", hide_index=True)


def bai7() -> None:
    page_header("Bài 7 — NSGA-II Pareto", "pymoo ElementwiseProblem đúng 24 biến, 4 mục tiêu; mặc định pop_size=100, n_gen=200 theo đề.")
    c1, c2 = st.columns(2)
    pop_size = c1.slider("Population size", 40, 200, 100, 20)
    n_gen = c2.slider("Số thế hệ", 40, 240, 200, 20)
    all_solutions, pareto, allocation_rows = cached_pareto(pop_size, n_gen)
    metric_row(
        [
            ("Số nghiệm Pareto", str(len(pareto)), None),
            ("Tăng trưởng cao nhất", f"{pareto['growth_gain'].max():,.0f}", None),
            ("Compromise score tốt nhất", f"{pareto.iloc[0]['compromise_score']:.3f}", None),
        ]
    )
    fig = px.scatter_3d(
        pareto,
        x="growth_gain",
        y="region_gini",
        z="emission_index",
        color="cyber_risk_index",
        hover_data=["compromise_score", "method"],
        title="NSGA-II Pareto scatter 3D",
    )
    st.plotly_chart(fig_layout(fig, 500), width="stretch")
    dimensions = ["growth_gain", "region_gini", "emission_index", "cyber_risk_index", "compromise_score"]
    fig = px.parallel_coordinates(pareto[dimensions], dimensions=dimensions, color="compromise_score", color_continuous_scale="Turbo", title="Parallel coordinates các nghiệm Pareto")
    st.plotly_chart(fig_layout(fig, 500), width="stretch")
    opportunity = pareto_opportunity_cost(pareto)
    st.markdown("### Câu 7.4.4 — Chi phí cơ hội của mục tiêu tăng trưởng")
    st.dataframe(opportunity.style.format("{:,.2f}", subset=["compromise", "growth_max", "change_pct_vs_compromise"]), width="stretch", hide_index=True)
    with st.expander("Phân bổ của nghiệm compromise tốt nhất"):
        best_id = int(pareto.iloc[0]["solution"])
        best_alloc = allocation_rows[allocation_rows["solution"] == best_id]
        if best_alloc.empty:
            st.warning("Môi trường local không chạy được extension pymoo. Docker bật AIDEOM_STRICT_SOLVERS=1 nên sẽ báo lỗi nếu không chạy được pymoo NSGA-II thật.")
        else:
            st.dataframe(best_alloc, width="stretch", hide_index=True)
    st.dataframe(pareto.head(20), width="stretch", hide_index=True)


def bai8(macro: pd.DataFrame) -> None:
    page_header("Bài 8 — Tối ưu động 2026-2035", "So sánh chiến lược mô phỏng, nghiệm SLSQP và benchmark Bellman equation đệ quy.")
    shock = st.checkbox("Mô phỏng cú sốc 2028 làm Y giảm 8%")
    paths, summary = compare_dynamic_strategies(macro, shock_2028=shock)
    selected_vars = st.multiselect("Biến quỹ đạo theo đề", ["K", "D", "AI", "H", "Y", "C"], default=["K", "D", "AI", "H", "Y", "C"])
    if not selected_vars:
        selected_vars = ["Y", "C"]
    long_paths = paths.melt(id_vars=["year", "strategy_name"], value_vars=selected_vars, var_name="state_variable", value_name="value")
    fig = px.line(long_paths, x="year", y="value", color="strategy_name", line_dash="state_variable", markers=True, title="Quỹ đạo K, D, AI, H, Y, C giai đoạn 2026-2035")
    fig.update_layout(xaxis_title="", yaxis_title="Giá trị theo đơn vị từng biến")
    st.plotly_chart(fig_layout(fig, 560), width="stretch")
    st.markdown("### Câu 8.3.1 — So sánh SLSQP với Bellman equation đệ quy")
    bellman_rows = paths[paths["strategy"] == "bellman_dp"][["year", "bellman_action", "investment_rate", "I_K", "I_D", "I_AI", "I_H", "Y", "C"]].copy()
    if not bellman_rows.empty:
        fig = px.bar(
            bellman_rows,
            x="year",
            y=["I_K", "I_D", "I_AI", "I_H"],
            title="Bellman DP — hành động tối ưu và phân bổ đầu tư theo năm",
            barmode="stack",
            hover_data=["bellman_action", "investment_rate"],
        )
        fig.update_layout(xaxis_title="", yaxis_title="Đầu tư")
        st.plotly_chart(fig_layout(fig, 430), width="stretch")
        st.dataframe(
            bellman_rows.style.format(
                {
                    "investment_rate": "{:.2%}",
                    "I_K": "{:,.2f}",
                    "I_D": "{:,.2f}",
                    "I_AI": "{:,.2f}",
                    "I_H": "{:,.2f}",
                    "Y": "{:,.2f}",
                    "C": "{:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    if shock:
        base_paths, base_summary = compare_dynamic_strategies(macro, shock_2028=False)
        shock_compare = summary[["strategy", "strategy_name", "welfare", "GDP_2035"]].merge(
            base_summary[["strategy", "welfare", "GDP_2035"]],
            on="strategy",
            suffixes=("_shock", "_base"),
        )
        shock_compare["delta_welfare"] = shock_compare["welfare_shock"] - shock_compare["welfare_base"]
        shock_compare["delta_GDP_2035"] = shock_compare["GDP_2035_shock"] - shock_compare["GDP_2035_base"]
        st.markdown("### Phân tích cú sốc 2028")
        st.dataframe(shock_compare.style.format("{:,.2f}", subset=shock_compare.select_dtypes(include=np.number).columns), width="stretch", hide_index=True)
        adjustment = shock_adjustment_analysis(macro)
        invest_adjustment = adjustment[adjustment["variable"].isin(["I_K", "I_D", "I_AI", "I_H", "investment_rate"])]
        fig = px.line(invest_adjustment, x="year", y="delta_pct", color="strategy_name", line_dash="variable", markers=True, title="Điều chỉnh phân bổ sau cú sốc 2028 so với kế hoạch")
        fig.update_layout(xaxis_title="", yaxis_title="Delta % so với baseline")
        st.plotly_chart(fig_layout(fig, 460), width="stretch")
        st.dataframe(invest_adjustment.head(40).style.format("{:,.2f}", subset=["base", "shock", "delta", "delta_pct"]), width="stretch", hide_index=True)
    summary_sorted = summary.sort_values("welfare", ascending=False)
    summary_numeric = summary_sorted.select_dtypes(include=np.number).columns
    st.dataframe(summary_sorted.style.format("{:,.2f}", subset=summary_numeric), width="stretch", hide_index=True)


def bai9(sectors: pd.DataFrame) -> None:
    page_header("Bài 9 — Lao động & AI", "PuLP/CBC tối đa hóa NetJob, Sankey nhóm dễ tổn thương và Markov chain M4.")
    c1, c2 = st.columns(2)
    cap = c1.slider("Trần đầu tư mỗi ngành", 3000, 10000, 6500, 500)
    apply_displaced_cap = c2.checkbox("Ràng buộc DisplacedJob <= 5% lao động", value=True)
    result, summary = solve_labor_allocation(sectors, sector_cap=float(cap), max_displaced_share=0.05 if apply_displaced_cap else None)
    if not summary["success"]:
        st.error(summary["status"])
        return
    metric_row(
        [
            ("NetJob tổng", f"{summary['total_net_jobs']:,.0f}", None),
            ("Việc bị thay thế", f"{summary['total_displaced_jobs']:,.0f}", None),
            ("Năng lực đào tạo lại", f"{summary['total_retraining_capacity']:,.0f}", None),
            ("Solver", str(summary["solver"]), None),
        ]
    )
    fig = px.bar(result, x="sector_name_vi", y=["new_jobs", "upgraded_jobs", "displaced_jobs"], title="Luồng việc làm theo ngành", barmode="group")
    fig.update_layout(xaxis_title="", yaxis_title="Việc làm")
    st.plotly_chart(fig_layout(fig, 480), width="stretch")
    flows = vulnerable_labor_flows(result)
    if not flows.empty:
        labels = pd.Index(pd.unique(pd.concat([flows["source"], flows["target"]], ignore_index=True))).tolist()
        index = {label: i for i, label in enumerate(labels)}
        fig = go.Figure(
            data=[
                go.Sankey(
                    node=dict(label=labels, pad=18, thickness=14, color=["#60a5fa"] * len(labels)),
                    link=dict(source=[index[v] for v in flows["source"]], target=[index[v] for v in flows["target"]], value=flows["value"].tolist()),
                )
            ]
        )
        fig.update_layout(title="Sankey nhóm lao động dễ tổn thương", height=430)
        st.plotly_chart(fig_layout(fig), width="stretch")
    threshold = manufacturing_retraining_threshold(float(result.loc[result["sector_name_en"] == "Manufacturing", "x_AI_trillion_VND"].iloc[0]))
    st.info(f"Ngưỡng đào tạo ngành chế biến chế tạo: x_H >= {threshold['x_H_required']:,.1f} tỷ VND.")
    max_ai_threshold = manufacturing_threshold_at_max_ai(float(cap))
    st.info(f"Câu 9.4.2 khi x_AI ngành chế biến chế tạo đạt trần {cap:,.0f}: x_H >= {max_ai_threshold['x_H_required']:,.1f} tỷ VND.")
    markov_paths, transition = labor_markov_chain(result)
    vulnerable_names = result[result["sector_name_en"].isin(["Agriculture-Forestry-Fishery", "Construction", "Wholesale-Retail"])]["sector_name_vi"].tolist()
    markov_vulnerable = markov_paths[markov_paths["sector_name_vi"].isin(vulnerable_names)]
    fig = px.area(markov_vulnerable, x="year", y="workers", color="state", facet_col="sector_name_vi", title="Markov chain lao động dễ tổn thương 2026-2035")
    st.plotly_chart(fig_layout(fig, 440), width="stretch")
    with st.expander("Ma trận chuyển trạng thái Markov theo ngành"):
        st.dataframe(transition.style.format("{:.3f}", subset=transition.select_dtypes(include=np.number).columns), width="stretch", hide_index=True)
    st.dataframe(result, width="stretch", hide_index=True)


def bai10() -> None:
    page_header("Bài 10 — Stochastic SP", "Pyomo two-stage SP, ưu tiên CBC/GLPK như đề; Docker bật strict solver để bắt lỗi nếu solver bắt buộc không chạy.")
    first, recourse, summary = solve_stochastic_program()
    metric_row(
        [
            ("SP objective", f"{summary['objective']:,.0f}", None),
            ("EVPI", f"{summary['EVPI']:,.0f}", None),
            ("VSS", f"{summary['VSS']:,.0f}", None),
        ]
    )
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(first, x="item_label", y="first_stage_budget", color="base_beta", title="First-stage allocation")
        st.plotly_chart(fig_layout(fig, 390), width="stretch")
    with c2:
        pivot = recourse.pivot_table(index="scenario_name", columns="item_label", values="recourse_budget")
        fig = px.imshow(pivot, text_auto=".0f", aspect="auto", color_continuous_scale="Magenta", title="Recourse theo kịch bản")
        st.plotly_chart(fig_layout(fig, 390), width="stretch")
    st.caption(f"Solver status: {summary['status']}")
    st.caption(f"Solver used: {summary['solver']}")
    det = deterministic_scenario_solutions()
    ev = expected_value_solution()
    regret = robust_regret_solution(grid_step=5000.0).head(10)
    c1, c2, c3 = st.columns(3)
    c1.metric("EV deterministic objective", f"{ev['expected_value_objective']:,.0f}")
    c2.metric("EV evaluated under uncertainty", f"{ev['objective_under_uncertainty']:,.0f}")
    c3.metric("Best robust max regret", f"{regret.iloc[0]['max_regret']:,.0f}")
    st.markdown("### Deterministic từng kịch bản")
    st.dataframe(det.style.format({"objective": "{:,.0f}", "x_I": "{:,.0f}", "x_D": "{:,.0f}", "x_AI": "{:,.0f}", "x_H": "{:,.0f}"}), width="stretch", hide_index=True)
    st.markdown("### Robust regret search")
    st.dataframe(regret.style.format("{:,.0f}", subset=["x_I", "x_D", "x_AI", "x_H", "max_regret", "mean_regret"]), width="stretch", hide_index=True)
    st.dataframe(recourse, width="stretch", hide_index=True)


def bai11() -> None:
    page_header("Bài 11 — Q-learning RL", "MDP 81 trạng thái, 5 hành động chính sách, huấn luyện tabular Q-learning.")
    episodes = st.slider("Số episode", 1000, 10000, 10000, 1000)
    q, curve, policy = cached_q_learning(episodes)
    fig = px.line(curve.rolling(100, min_periods=1).mean(), x="episode", y="total_reward", title="Learning curve trung bình trượt")
    fig.update_layout(xaxis_title="Episode", yaxis_title="Reward")
    st.plotly_chart(fig_layout(fig, 430), width="stretch")
    baseline = pd.DataFrame(
        {
            "policy": ["π* Q-learning", "Rule a1 cân bằng", "Rule a3 AI dẫn dắt", "Random"],
            "reward": [evaluate_q_policy(q), evaluate_fixed_policy(1), evaluate_fixed_policy(3), evaluate_random_policy()],
        }
    )
    c1, c2 = st.columns(2)
    with c1:
        st.dataframe(policy, width="stretch", hide_index=True)
    with c2:
        st.dataframe(baseline.style.format({"reward": "{:.3f}"}), width="stretch", hide_index=True)
    with st.expander("Mở rộng 11.3.5 — DQN stable-baselines3, 2 hidden layers x 64"):
        run_dqn = st.checkbox("Chạy DQN demo nhanh", value=False)
        if run_dqn:
            dqn = cached_dqn(1500)
            st.json(dqn)
        else:
            st.caption("Bật checkbox để train DQN demo. Tabular Q-learning là phần bắt buộc của đề.")


def bai12(macro: pd.DataFrame, sectors: pd.DataFrame, regions: pd.DataFrame, vietnam_geojson: dict) -> None:
    page_header("Bài 12 — AIDEOM tích hợp", "Tích hợp M1-M6: dự báo, readiness, phân bổ, lao động, rủi ro và dashboard ra quyết định.")
    t1, t2, t3, t4, s1, s2, s3, s4, s5, t9 = st.tabs(["📊 Tổng quan (M1-M2)", "💰 Phân bổ (M3)", "⚠️ Rủi ro (M4-M5)", "🤖 RL (M6)", "S1", "S2", "S3", "S4", "S5", "🧪 Test 2030"])
    paths, summary, s5_shares = integrated_scenario_summary(macro, sectors, regions)
    map_ready = readiness_map_table(regions)
    with t1:
        bai1(macro)
        st.markdown("<hr class='section-rule'>", unsafe_allow_html=True)
        st.markdown("## M2 — Đánh giá sẵn sàng số")
        c1, c2 = st.columns([1.1, 1])
        with c1:
            boundary_layer = pd.DataFrame(
                {
                    "NAME": ["Vietnam"],
                    "boundary_score": [float(map_ready["digital_ai_readiness_score"].mean())],
                }
            )
            fig = px.choropleth_mapbox(
                boundary_layer,
                geojson=vietnam_geojson,
                locations="NAME",
                featureidkey="properties.NAME",
                color="boundary_score",
                hover_name="NAME",
                hover_data={
                    "boundary_score": ":.1f",
                },
                center={"lat": 16.0, "lon": 106.0},
                zoom=4.1,
                opacity=0.34,
                height=480,
                title="Bản đồ Digital Index + AI Readiness trên GeoJSON Việt Nam",
                color_continuous_scale="Viridis",
            )
            fig.add_trace(
                px.scatter_mapbox(
                    map_ready,
                    lat="lat",
                    lon="lon",
                    size="digital_ai_readiness_score",
                    color="ai_readiness_0_100",
                    hover_name="region_name_vi",
                    hover_data={
                        "digital_index_0_100": ":.1f",
                        "ai_readiness_0_100": ":.1f",
                        "trained_labor_pct": ":.1f",
                        "lat": False,
                        "lon": False,
                    },
                    color_continuous_scale="Turbo",
                ).data[0]
            )
            fig.update_layout(mapbox_style="carto-darkmatter")
            st.plotly_chart(fig_layout(fig), width="stretch")
            with st.expander("GeoJSON đang dùng"):
                st.json({"file": "data/vietnam.geojson", "features": len(vietnam_geojson.get("features", [])), "source": "C:\\Users\\buiho\\Downloads\\vietnam.geojson"})
        with c2:
            fig = px.bar(topsis(regions), x="topsis_score", y="region_name_vi", orientation="h", color="ai_readiness_0_100", title="TOPSIS 6 vùng")
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig_layout(fig, 420), width="stretch")
        st.dataframe(
            map_ready[["region_name_vi", "digital_index_0_100", "ai_readiness_0_100", "digital_ai_readiness_score", "readiness_gap"]].style.format("{:,.2f}", subset=["digital_index_0_100", "ai_readiness_0_100", "digital_ai_readiness_score", "readiness_gap"]),
            width="stretch",
            hide_index=True,
        )
    with t2:
        result = solve_region_allocation_pulp(regions)
        metric_row([("S5 shares K/D/AI/H", " / ".join(f"{v:.0%}" for v in s5_shares), None), ("GDP gain M3", f"{result['gdp_gain']:,.0f}", None)])
        fig = px.imshow(result["matrix"], text_auto=".0f", aspect="auto", color_continuous_scale="YlGnBu", title="M3 allocation heatmap")
        st.plotly_chart(fig_layout(fig, 460), width="stretch")
        st.dataframe(compare_region_solvers(regions).style.format({"gdp_gain": "{:,.2f}", "fairness_shortfall": "{:,.2f}"}), width="stretch", hide_index=True)
        region_time = region_time_allocation_plan(regions)
        rt_summary = region_time.groupby(["year", "item_label"], as_index=False)["time_adjusted_amount_trillion_VND"].sum()
        fig = px.area(rt_summary, x="year", y="time_adjusted_amount_trillion_VND", color="item_label", title="M3 phân bổ ngành-vùng-thời gian 2026-2035")
        st.plotly_chart(fig_layout(fig, 430), width="stretch")
    with t3:
        fig = px.scatter(summary, x="emission_index", y="cyber_risk_index", size="net_jobs_model", color="scenario_name", hover_data=["dependency_index"], title="Trade-off rủi ro")
        st.plotly_chart(fig_layout(fig, 430), width="stretch")
        result, labor_summary = solve_labor_allocation(sectors)
        metric_row(
            [
                ("NetJob model tốt nhất", f"{summary['net_jobs_model'].max():,.0f}", None),
                ("NetJob LP toàn bộ", f"{labor_summary['total_net_jobs']:,.0f}", None),
                ("Rủi ro mạng thấp nhất", f"{summary['cyber_risk_index'].min():,.0f}", None),
                ("Dependency thấp nhất", f"{summary['dependency_index'].min():,.0f}", None),
            ]
        )
        st.caption("NetJob model trong bảng kịch bản được tính bằng PuLP/CBC Bài 9 theo từng tỷ trọng chính sách.")
        st.dataframe(result.head(8), width="stretch", hide_index=True)
    with t4:
        st.markdown("## M6 — Chính sách thích nghi bằng Q-learning")
        rl_policy, rl_compare = cached_bai12_rl_summary(1000)
        c1, c2 = st.columns(2)
        with c1:
            st.dataframe(rl_policy, width="stretch", hide_index=True)
        with c2:
            st.dataframe(rl_compare.style.format("{:.4f}", subset=["reward", "K_share", "D_share", "AI_share", "H_share"]), width="stretch", hide_index=True)
        fig = px.bar(rl_compare, x="reward", y="policy", orientation="h", color="reward", title="So sánh reward RL và rule-based trong pipeline Bài 12")
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_title="Reward trung bình", yaxis_title="")
        st.plotly_chart(fig_layout(fig, 430), width="stretch")
    scenario_tabs = [s1, s2, s3, s4, s5]
    for tab, scenario_code in zip(scenario_tabs, ["S1", "S2", "S3", "S4", "S5"]):
        with tab:
            row = summary.loc[summary["scenario"] == scenario_code].iloc[0]
            scenario_path = paths[paths["scenario"] == scenario_code]
            metric_row(
                [
                    ("GDP 2030", f"{row['GDP_2030_trillion_VND']:,.0f}", None),
                    ("CAGR 2025-2030", f"{row['CAGR_2025_2030_pct']:.2f}%", None),
                    ("NetJob model", f"{row['net_jobs_model']:,.0f}", None),
                    ("Cyber risk", f"{row['cyber_risk_index']:,.0f}", None),
                    ("Dependency", f"{row['dependency_index']:,.0f}", None),
                ]
            )
            fig = px.line(scenario_path, x="year", y="GDP_trillion_VND", markers=True, title=f"{row['scenario_name']} — GDP path")
            st.plotly_chart(fig_layout(fig, 380), width="stretch")
            st.dataframe(row.to_frame("value"), width="stretch")
    with t9:
        fig = px.line(paths, x="year", y="GDP_trillion_VND", color="scenario_name", markers=True, title="5 kịch bản chính sách")
        st.plotly_chart(fig_layout(fig, 430), width="stretch")
        test = summary[summary["scenario"].isin(["S1", "S3", "S5"])][
            ["scenario", "scenario_name", "GDP_2030_trillion_VND", "CAGR_2025_2030_pct", "net_jobs_model", "emission_index", "cyber_risk_index", "dependency_index"]
        ].sort_values("scenario")
        st.markdown("### Bảng test S1, S3, S5 năm 2030")
        st.dataframe(test.style.format("{:,.2f}", subset=["GDP_2030_trillion_VND", "CAGR_2025_2030_pct", "net_jobs_model", "emission_index", "cyber_risk_index", "dependency_index"]), width="stretch", hide_index=True)
        st.markdown("### Mapping 5 kịch bản theo rubric")
        rubric = rubric_scenario_mapping(summary)
        st.dataframe(rubric[["scenario", "scenario_name", "rubric_label", "GDP_2030_trillion_VND", "net_jobs_model", "emission_index", "cyber_risk_index", "dependency_index"]].style.format("{:,.2f}", subset=["GDP_2030_trillion_VND", "net_jobs_model", "emission_index", "cyber_risk_index", "dependency_index"]), width="stretch", hide_index=True)
        st.markdown("### 5 kịch bản rubric: Cơ sở, AI-Centric, Cân bằng vùng, Xanh hóa, Khủng hoảng")
        rubric_true = rubric_policy_summary(macro, sectors, regions)
        st.dataframe(
            rubric_true.style.format(
                "{:,.2f}",
                subset=["GDP_2030_trillion_VND", "CAGR_2025_2030_pct", "net_jobs_model", "emission_index", "cyber_risk_index", "dependency_index", "K_share", "D_share", "AI_share", "H_share"],
            ),
            width="stretch",
            hide_index=True,
        )
        summary_numeric = summary.select_dtypes(include=np.number).columns
        st.dataframe(summary.style.format("{:,.2f}", subset=summary_numeric), width="stretch", hide_index=True)


def coverage_page() -> None:
    page_header("Rà soát đề .md", "Các phần đã được đưa vào sau khi đối chiếu lại đề bài.")
    rows = [
        ("Bài 1", "Có", "Cobb-Douglas, TFP, MAPE, growth decomposition, GDP 2030"),
        ("Bài 2", "Có", "PuLP/CBC LP 4 hạng mục, dual values, shadow price, bảng B=100/120/140, case x3>=30, SciPy cross-check"),
        ("Bài 3", "Có", "Priority 10 ngành, sensitivity AI weight, so sánh trọng số tăng trưởng/bao trùm"),
        ("Bài 4", "Có", "LP vùng-hạng mục bằng PuLP/CBC, CVXPY/SciPy cross-check, bảng chi phí kinh tế của ràng buộc công bằng C5"),
        ("Bài 5", "Có", "MIP 15 dự án bằng PuLP/CBC; case 100k và case bắt buộc P1+P2"),
        ("Bài 6", "Có", "TOPSIS numpy, entropy weight, sensitivity w_AI=0.10-0.40, kiểm tra Top-3, AHP mở rộng"),
        ("Bài 7", "Có", "pymoo NSGA-II ElementwiseProblem 24 biến, scatter 3D, parallel coordinates, TOPSIS compromise, opportunity cost"),
        ("Bài 8", "Có", "Dynamic path K/D/AI/H/Y/C 2026-2035, SLSQP tối ưu, Bellman equation đệ quy, cú sốc 2028 và điều chỉnh I_K/I_D/I_AI/I_H"),
        ("Bài 9", "Có", "PuLP/CBC NetJob LP, threshold max-AI, retraining, Sankey, DisplacedJob <= 5%, Markov chain"),
        ("Bài 10", "Có", "Pyomo stochastic LP ưu tiên CBC/GLPK, deterministic scenarios, EV, SP, VSS, EVPI, robust regret"),
        ("Bài 11", "Có", "Q-learning 10.000 episodes, π* vs a1/a3/random, gymnasium.Env, DQN extension"),
        ("Bài 12", "Có", "M1-M6 tích hợp, bản đồ Digital Index + AI Readiness, M3 vùng-thời gian, dependency KPI, 5 tab S1-S5, kịch bản rubric Cơ sở/AI-Centric/Cân bằng vùng/Xanh hóa/Khủng hoảng, bảng test S1/S3/S5"),
    ]
    df = pd.DataFrame(rows, columns=["Bài", "Trạng thái", "Ghi chú"])
    st.dataframe(df, width="stretch", hide_index=True)


def sidebar_nav() -> str:
    st.sidebar.markdown("### VN AIDEOM-VN")
    st.sidebar.markdown("<span class='muted'>Mô hình ra quyết định phát triển kinh tế VN trong kỉ nguyên AI</span>", unsafe_allow_html=True)
    st.sidebar.markdown("---")
    options = {
        "🏠 Trang chủ": "home",
        "🌱 Bài 1 — Cobb-Douglas + AI": "bai1",
        "💰 Bài 2 — LP ngân sách số": "bai2",
        "📊 Bài 3 — Priority 10 ngành": "bai3",
        "🗺️ Bài 4 — LP ngành-vùng": "bai4",
        "🎯 Bài 5 — MIP 15 dự án": "bai5",
        "🏆 Bài 6 — TOPSIS 6 vùng": "bai6",
        "🌐 Bài 7 — NSGA-II Pareto": "bai7",
        "⏳ Bài 8 — Động 2026-2035": "bai8",
        "👷 Bài 9 — Lao động & AI": "bai9",
        "🎲 Bài 10 — Stochastic SP": "bai10",
        "🤖 Bài 11 — Q-learning RL": "bai11",
        "VN  Bài 12 — AIDEOM tích hợp": "bai12",
        "✅ Rà soát đề .md": "coverage",
    }
    label = st.sidebar.radio("Điều hướng", list(options.keys()), label_visibility="collapsed")
    st.sidebar.markdown("---")
    st.sidebar.caption("Dữ liệu: NSO, MoST, MIC, MPI, WB, GII 2025")
    return options[label]


def main() -> None:
    inject_css()
    macro, sectors, regions, priorities, checks, vietnam_geojson = load_all()
    page = sidebar_nav()
    if page == "home":
        home_page(macro, sectors, regions)
    elif page == "bai1":
        bai1(macro)
    elif page == "bai2":
        bai2()
    elif page == "bai3":
        bai3(sectors)
    elif page == "bai4":
        bai4(regions)
    elif page == "bai5":
        bai5()
    elif page == "bai6":
        bai6(regions)
    elif page == "bai7":
        bai7()
    elif page == "bai8":
        bai8(macro)
    elif page == "bai9":
        bai9(sectors)
    elif page == "bai10":
        bai10()
    elif page == "bai11":
        bai11()
    elif page == "bai12":
        bai12(macro, sectors, regions, vietnam_geojson)
    elif page == "coverage":
        coverage_page()
        st.markdown("### Kiểm tra dữ liệu")
        st.dataframe(checks, width="stretch", hide_index=True)
        st.markdown("### Dữ liệu tự sinh: vietnam_priorities.csv")
        st.dataframe(priorities, width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
