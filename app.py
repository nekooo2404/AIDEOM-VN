from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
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
from aideom_vn.constants import (
    BETA_MATRIX,
    ITEM_LABELS,
    ITEMS,
    REGION_CODES,
    STOCHASTIC_BETA_BASE,
    STOCHASTIC_BETA_SCENARIO,
    STOCHASTIC_SCENARIOS,
)
from aideom_vn.data_loader import load_macro, load_regions, load_sectors, load_vietnam_geojson
from aideom_vn.dynamic import INITIAL_STATE, bellman_dynamic_program, compare_dynamic_strategies, dynamic_path_diagnostics, shock_adjustment_analysis
from aideom_vn.labor import labor_markov_chain, manufacturing_retraining_threshold, manufacturing_threshold_at_max_ai, solve_labor_allocation, vulnerable_labor_flows
from aideom_vn.production import estimate_tfp, fitted_output, forecast_2030, growth_decomposition, var_extension_forecast
from aideom_vn.readiness import (
    SECTOR_PRIORITY_WEIGHTS,
    TOPSIS_CRITERIA,
    TOPSIS_CRITERIA_LABELS,
    TOPSIS_EXPERT_WEIGHTS,
    ai_weight_sensitivity,
    ahp_topsis,
    compare_topsis_weights,
    normalize_topsis_weights,
    policy_weight_comparison,
    rescale_topsis_ai_weight,
    scikit_criteria_topsis,
    sector_priority,
    topsis,
    topsis_ai_weight_sensitivity,
    topsis_weight_mapping_to_array,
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


st.set_page_config(page_title="AIDEOM-VN", page_icon="VN", layout="wide", initial_sidebar_state="expanded")

PLOT_TEMPLATE = "plotly_white"
ACCENT = "#2563eb"
ACTIVE = "#2563eb"
BG = "#ffffff"
PANEL = "#eef6ff"
TEXT = "#111827"
TEXT_MUTED = "#6b7280"
GRID = "#e5edf5"
BAR_BLUE = "#b7d6ee"
BAR_BLUE_DARK = "#2b6da3"
BAR_GREEN = "#e7f4d5"
BAR_RED = "#f8cfd0"
COLORWAY = ["#2b6da3", "#8fc2e6", "#dff0c9", "#ef4444", "#7aa6c8", "#b4d79a"]


def inject_css() -> None:
    st.markdown(
        f"""
        <style>
          :root {{
            --accent: {ACCENT};
            --active: {ACTIVE};
            --bg: {BG};
            --panel: {PANEL};
            --text: {TEXT};
            --muted: {TEXT_MUTED};
            --grid: {GRID};
          }}
          .stApp {{
            background: var(--bg);
            color: var(--text);
          }}
          [data-testid="stHeader"] {{
            background: rgba(255,255,255,0.86);
            border-bottom: 1px solid rgba(226,232,240,0.72);
          }}
          [data-testid="stSidebar"] {{
            background: #f2f5f9;
            border-right: 1px solid rgba(203,213,225,0.9);
          }}
          [data-testid="stSidebar"] * {{
            color: #1f2937;
          }}
          .block-container {{
            padding-top: 2.6rem;
            max-width: 1460px;
          }}
          h1, h2, h3 {{
            letter-spacing: 0;
            color: var(--text);
          }}
          h1 {{
            font-size: clamp(2.2rem, 3vw, 3rem);
            font-weight: 850;
            margin-bottom: 0.2rem;
          }}
          h2 {{
            font-size: clamp(1.55rem, 2vw, 2rem);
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
          .section-rule {{
            border: 0;
            border-top: 1px solid rgba(203,213,225,0.88);
            margin: 2.6rem 0 2.2rem 0;
          }}
          .metric-card {{
            min-height: 118px;
            background: linear-gradient(180deg, #f1f7ff 0%, #eef6ff 100%);
            border: 1px solid rgba(219,234,254,0.95);
            border-radius: 8px;
            padding: 1rem 1.1rem;
            box-shadow: 0 12px 24px rgba(59, 130, 246, 0.08);
          }}
          .metric-label {{
            color: #1d4ed8;
            font-size: 0.95rem;
            font-weight: 750;
          }}
          .metric-value {{
            color: #0f172a;
            font-size: clamp(1.35rem, 1.8vw, 1.9rem);
            line-height: 1.12;
            font-weight: 850;
            margin-top: 0.35rem;
            overflow-wrap: anywhere;
            font-variant-numeric: tabular-nums;
          }}
          .metric-delta {{
            color: var(--muted);
            font-style: italic;
            font-size: 0.84rem;
            margin-top: 0.75rem;
          }}
          .pill {{
            display: inline-block;
            background: #ecfdf5;
            color: #047857;
            border: 1px solid rgba(16,185,129,0.25);
            border-radius: 999px;
            padding: 0.25rem 0.55rem;
            margin-top: 0.5rem;
            font-weight: 700;
            font-size: 0.9rem;
          }}
          .panel {{
            background: #f8fbff;
            border: 1px solid rgba(203,213,225,0.9);
            border-radius: 8px;
            padding: 1rem 1.15rem;
          }}
          .rl-model-strip {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.55rem;
            margin: 0.65rem 0 1rem 0;
          }}
          .rl-chip {{
            display: inline-flex;
            align-items: center;
            min-height: 28px;
            border-radius: 999px;
            padding: 0.18rem 0.62rem;
            background: #f8fafc;
            border: 1px solid rgba(203,213,225,0.95);
            color: #334155;
            font-size: 0.82rem;
            font-weight: 750;
          }}
          .rl-chip-accent {{
            background: linear-gradient(135deg, #fb7185, #8b5cf6);
            color: #ffffff;
            border-color: transparent;
          }}
          .rl-formula {{
            color: #334155;
            font-weight: 700;
            line-height: 1.8;
            margin-bottom: 0.85rem;
          }}
          .rl-success {{
            background: #ecfdf5;
            border: 1px solid rgba(16,185,129,0.25);
            border-radius: 8px;
            color: #047857;
            font-weight: 800;
            padding: 0.85rem 1rem;
            margin: 1rem 0 1.35rem 0;
          }}
          div[data-testid="stMetric"] {{
            background: transparent;
            border: 0;
            padding: 0;
          }}
          div[data-testid="stMetricValue"] {{
            color: #0f172a;
            font-weight: 850;
          }}
          div[data-testid="stMetricLabel"] {{
            color: #1d4ed8;
          }}
          .stButton > button {{
            background: #2563eb;
            color: white;
            border: 0;
            border-radius: 999px;
            padding: 0.55rem 1.35rem;
            font-weight: 750;
          }}
          .stButton > button:hover {{
            background: #1d4ed8;
            transform: translateY(-1px);
          }}
          .stButton > button:active {{
            transform: translateY(1px) scale(0.99);
          }}
          .stTabs [data-baseweb="tab-list"] {{
            gap: 0;
            border-bottom: 1px solid rgba(203,213,225,0.9);
          }}
          .stTabs [data-baseweb="tab"] {{
            background: #f8fafc;
            border: 1px solid rgba(203,213,225,0.72);
            border-bottom: 0;
            padding: 0.5rem 0.9rem;
            color: #334155;
          }}
          .stTabs [aria-selected="true"] {{
            background: #eaf3ff !important;
            color: #1d4ed8 !important;
            border-top: 3px solid var(--active) !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"] {{
            margin: 0.04rem 0;
            padding: 0.22rem 0.32rem 0.22rem 0.12rem;
            align-items: center;
            border-radius: 7px;
            transition: background 140ms ease, box-shadow 140ms ease, color 140ms ease;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"]:hover {{
            background: rgba(219,234,254,0.52);
          }}
          div[role="radiogroup"] label[data-baseweb="radio"] > div:first-child {{
            border-color: #94a3b8 !important;
            background: #ffffff !important;
            box-shadow: inset 0 0 0 2px #ffffff !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"] > div:first-child div {{
            background-color: transparent !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) {{
            background: #dbeafe !important;
            box-shadow: inset 3px 0 0 var(--active);
            color: #0f172a;
            font-weight: 800;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) p,
          div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) span {{
            color: #0f172a !important;
            font-weight: 800 !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) > div:first-child {{
            border-color: var(--active);
            background: #dbeafe;
            box-shadow: inset 0 0 0 4px rgba(37, 99, 235, 0.18) !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) > div:first-child div {{
            background-color: var(--active) !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"][aria-checked="true"] > div:first-child {{
            border-color: var(--active);
            background: #dbeafe;
            box-shadow: inset 0 0 0 4px rgba(37, 99, 235, 0.18) !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"][aria-checked="true"] > div:first-child div {{
            background-color: var(--active) !important;
          }}
          div[role="radiogroup"] label[data-baseweb="radio"][aria-checked="false"] > div:first-child div {{
            background-color: transparent !important;
          }}
          [data-testid="stSelectbox"] div {{
            color: var(--text);
          }}
          [data-testid="stSlider"] [role="slider"] {{
            background-color: var(--active);
            border-color: var(--active);
          }}
          [data-testid="stSlider"] [data-testid="stTickBar"] {{
            background: #dbeafe;
          }}
          [data-testid="stDataFrameResizable"] {{
            border-radius: 8px;
          }}
          .stAlert {{
            border-radius: 8px;
          }}
          .stCaption, small {{
            color: var(--muted) !important;
          }}
          .coverage-table td, .coverage-table th {{
            border-bottom: 1px solid rgba(203,213,225,0.9);
            padding: 0.55rem 0.7rem;
          }}
          .coverage-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.95rem;
            color: var(--text);
          }}
          @media (max-width: 760px) {{
            .block-container {{
              padding-left: 1rem;
              padding-right: 1rem;
            }}
            .metric-card {{
              min-height: 96px;
              margin-bottom: 0.5rem;
            }}
            .metric-value {{
              font-size: 1.35rem;
            }}
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data
def load_all() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    return load_macro(), load_sectors(), load_regions(), load_vietnam_geojson()


@st.cache_data
def cached_pareto(pop_size: int = 100, n_gen: int = 200) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return solve_nsga2_pareto(pop_size=pop_size, n_gen=n_gen)


@st.cache_data
def cached_q_learning(
    episodes: int = 10000,
    learning_rate: float = 0.10,
    discount: float = 0.95,
    seed: int = 42,
    epsilon_decay_episodes: int = 10000,
) -> tuple[np.ndarray, pd.DataFrame, pd.DataFrame]:
    q, curve = train_q_learning(
        episodes=episodes,
        learning_rate=learning_rate,
        discount=discount,
        seed=seed,
        epsilon_decay_episodes=epsilon_decay_episodes,
    )
    return q, curve, policy_for_states(q)


@st.cache_data
def cached_bai12_rl_summary(episodes: int = 1000) -> tuple[pd.DataFrame, pd.DataFrame]:
    return rl_policy_summary(episodes=episodes)


@st.cache_data
def cached_dqn(total_timesteps: int = 1500) -> dict[str, float | bool | str | None]:
    return dqn_extension_baseline(total_timesteps=total_timesteps)


def fig_layout(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig.update_layout(
        template=PLOT_TEMPLATE,
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color=TEXT, family="Arial, Helvetica, sans-serif"),
        colorway=COLORWAY,
        margin=dict(l=28, r=24, t=58, b=48),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        title=dict(font=dict(size=17, color=TEXT)),
    )
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zerolinecolor=GRID, linecolor="#cbd5e1", automargin=True)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zerolinecolor=GRID, linecolor="#cbd5e1", automargin=True)
    if height:
        fig.update_layout(height=height)
    return fig


def soft_chart_layout(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig_layout(fig, height)
    fig.update_layout(
        margin=dict(l=44, r=20, t=56, b=62),
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="center", x=0.5, bgcolor="rgba(0,0,0,0)"),
        title=dict(font=dict(size=16, color=TEXT)),
    )
    fig.update_traces(line=dict(width=2.4), marker=dict(size=7))
    fig.update_xaxes(title_font=dict(size=12), tickfont=dict(color="#64748b"), gridcolor="#eef2f7")
    fig.update_yaxes(title_font=dict(size=12), tickfont=dict(color="#64748b"), gridcolor="#eef2f7")
    return fig


def bai8_line_layout(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig_layout(fig, height)
    fig.update_layout(
        margin=dict(l=48, r=20, t=54, b=72),
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="center", x=0.5, bgcolor="rgba(0,0,0,0)"),
        title=dict(font=dict(size=16, color=TEXT)),
        legend_title_text="",
    )
    fig.update_traces(line=dict(width=2.2), marker=dict(size=6))
    fig.update_xaxes(title_font=dict(size=12), tickfont=dict(color="#64748b"), gridcolor="#eef2f7")
    fig.update_yaxes(title_font=dict(size=12), tickfont=dict(color="#64748b"), gridcolor="#eef2f7")
    return fig


def bai8_bar_layout(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig_layout(fig, height)
    fig.update_layout(
        margin=dict(l=44, r=20, t=56, b=76),
        legend=dict(orientation="h", yanchor="top", y=-0.24, xanchor="left", x=0.0, bgcolor="rgba(0,0,0,0)", traceorder="reversed"),
        title=dict(font=dict(size=16, color=TEXT)),
    )
    fig.update_traces(marker_line_width=0)
    fig.update_xaxes(title_font=dict(size=12), tickfont=dict(color="#64748b"), gridcolor="#eef2f7")
    fig.update_yaxes(title_font=dict(size=12), tickfont=dict(color="#64748b"), gridcolor="#eef2f7", rangemode="tozero")
    return fig


def rl_curve_layout(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig_layout(fig, height)
    fig.update_layout(
        margin=dict(l=42, r=28, t=56, b=48),
        legend=dict(orientation="v", yanchor="top", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)"),
        title=dict(font=dict(size=16, color=TEXT)),
    )
    fig.update_xaxes(gridcolor="#eef2f7", zeroline=False)
    fig.update_yaxes(gridcolor="#eef2f7", zeroline=False)
    return fig


def metric_row(items: list[tuple[str, str, str | None]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value, delta) in zip(cols, items):
        with col:
            delta_html = f"<div class='metric-delta'>{delta}</div>" if delta else ""
            st.markdown(
                f"<div class='metric-card'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div>{delta_html}</div>",
                unsafe_allow_html=True,
            )


def section_rule() -> None:
    st.markdown("<hr class='section-rule'>", unsafe_allow_html=True)


def fmt_number(value: float, digits: int = 0, suffix: str = "") -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):,.{digits}f}{suffix}"


def heatmap_chart(
    matrix: pd.DataFrame,
    title: str,
    colorbar_title: str,
    height: int = 460,
    colorscale: str | list | None = "Blues",
    text_format: str = ".1f",
) -> go.Figure:
    z = matrix.to_numpy(dtype=float)
    text = np.vectorize(lambda v: format(v, text_format))(z)
    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=[str(v) for v in matrix.columns],
            y=[str(v) for v in matrix.index],
            colorscale=colorscale,
            colorbar=dict(title=colorbar_title),
            text=text,
            texttemplate="%{text}",
            hovertemplate="%{y}<br>%{x}: %{z:,.2f}<extra></extra>",
            xgap=2,
            ygap=2,
        )
    )
    fig.update_layout(title=title)
    fig.update_xaxes(tickangle=-25, side="bottom")
    return fig_layout(fig, height)


def page_header(title: str, subtitle: str | None = None) -> None:
    st.markdown(f"## {title}")
    if subtitle:
        st.markdown(f"<div class='muted'>{subtitle}</div>", unsafe_allow_html=True)


def sector_tables(sectors: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    ranked = sector_priority(sectors)
    raw = sectors.copy()
    raw["productivity_million_VND_per_worker"] = (
        11511.9 * raw["gdp_share_2024_pct"] / 100.0 / raw["labor_million"]
    )
    raw_table = raw[
        [
            "sector_name_vi",
            "growth_rate_2024_pct",
            "productivity_million_VND_per_worker",
            "spillover_coef_0_1",
            "export_billion_USD",
            "labor_million",
            "ai_readiness_0_100",
            "automation_risk_pct",
        ]
    ].rename(
        columns={
            "sector_name_vi": "Ngành",
            "growth_rate_2024_pct": "Tăng trưởng (%)",
            "productivity_million_VND_per_worker": "Năng suất",
            "spillover_coef_0_1": "Lan tỏa",
            "export_billion_USD": "Xuất khẩu",
            "labor_million": "Việc làm",
            "ai_readiness_0_100": "AI Readiness",
            "automation_risk_pct": "Rủi ro tự động hóa",
        }
    )
    normalized = ranked[
        [
            "sector_name_vi",
            "growth",
            "productivity",
            "spillover",
            "export",
            "employment",
            "ai",
            "risk_penalty",
        ]
    ].rename(
        columns={
            "sector_name_vi": "Ngành",
            "growth": "Tăng trưởng (%)",
            "productivity": "Năng suất",
            "spillover": "Lan tỏa",
            "export": "Xuất khẩu",
            "employment": "Việc làm",
            "ai": "AI Readiness",
            "risk_penalty": "Rủi ro tự động hóa",
        }
    )
    return raw_table, normalized


def regional_beta_table(regions: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        BETA_MATRIX,
        index=regions["region_name_vi"].tolist(),
        columns=[ITEM_LABELS[item] for item in ITEMS],
    )


def topsis_weight_controls(prefix: str = "bai6") -> tuple[np.ndarray, pd.DataFrame]:
    base = normalize_topsis_weights(TOPSIS_EXPERT_WEIGHTS)
    st.markdown("#### Trọng số TOPSIS đang dùng")
    cols = st.columns(4)
    selected: dict[str, float] = {}
    for index, criterion in enumerate(TOPSIS_CRITERIA):
        label = TOPSIS_CRITERIA_LABELS.get(criterion, criterion)
        with cols[index % len(cols)]:
            selected[criterion] = st.slider(
                label,
                min_value=0.0,
                max_value=1.0,
                value=float(base[index]),
                step=0.01,
                key=f"{prefix}_weight_{criterion}",
            )
    weights = topsis_weight_mapping_to_array(selected)
    table = pd.DataFrame(
        {
            "Tiêu chí": [TOPSIS_CRITERIA_LABELS.get(criterion, criterion) for criterion in TOPSIS_CRITERIA],
            "Trọng số nhập": [selected[criterion] for criterion in TOPSIS_CRITERIA],
            "Trọng số chuẩn hóa": weights,
        }
    )
    return weights, table


def stochastic_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    scenarios = pd.DataFrame(
        [
            {
                "Kịch bản": data["name"],
                "Tăng trưởng TG (%)": data["growth_world"],
                "FDI (tỷ USD/năm)": data["fdi"],
                "Xuất khẩu VN tăng (%)": data["export_growth"],
                "Xác suất": data["prob"],
            }
            for data in STOCHASTIC_SCENARIOS.values()
        ]
    )
    beta = pd.DataFrame(
        STOCHASTIC_BETA_SCENARIO.T,
        index=[ITEM_LABELS[item] for item in ITEMS],
        columns=[data["name"] for data in STOCHASTIC_SCENARIOS.values()],
    )
    beta.insert(0, "Cơ bản", STOCHASTIC_BETA_BASE)
    return scenarios, beta


def all_state_policy_counts(q: np.ndarray) -> pd.DataFrame:
    rows = []
    for state in np.ndindex(3, 3, 3, 3):
        action = int(np.argmax(q[state]))
        rows.append({"action": f"a{action} - {policy_name(action)}"})
    return pd.DataFrame(rows).value_counts("action").reset_index(name="Số trạng thái")


def q_policy_grid(q: np.ndarray) -> pd.DataFrame:
    rows = []
    labels = {
        "gdp_growth": ["GDP thấp", "GDP trung bình", "GDP cao"],
        "digital": ["D thấp", "D trung bình", "D cao"],
        "ai_capacity": ["AI thấp", "AI trung bình", "AI cao"],
        "unemployment_risk": ["U thấp", "U trung bình", "U cao"],
    }
    keys = list(labels)
    for state in np.ndindex(3, 3, 3, 3):
        action = int(np.argmax(q[state]))
        rows.append(
            {
                "Trạng thái": " | ".join(labels[key][state[idx]] for idx, key in enumerate(keys)),
                "GDP": labels["gdp_growth"][state[0]],
                "D": labels["digital"][state[1]],
                "AI": labels["ai_capacity"][state[2]],
                "U": labels["unemployment_risk"][state[3]],
                "Hành động": f"a{action}",
                "Chính sách": policy_name(action),
                "Q*": float(q[state + (action,)]),
            }
        )
    return pd.DataFrame(rows)


def policy_name(action: int) -> str:
    names = {
        0: "Truyền thống",
        1: "Cân bằng",
        2: "Số hóa nhanh",
        3: "AI dẫn dắt",
        4: "Bao trùm",
    }
    return names[action]


def scenario_score_table(summary: pd.DataFrame) -> pd.DataFrame:
    out = summary.copy()
    benefit_cols = ["GDP_2030_trillion_VND", "net_jobs_model"]
    cost_cols = ["emission_index", "cyber_risk_index", "dependency_index", "region_gini"]
    for col in benefit_cols:
        out[f"{col}_norm"] = (out[col] - out[col].min()) / (out[col].max() - out[col].min() + 1e-9)
    for col in cost_cols:
        out[f"{col}_norm"] = (out[col].max() - out[col]) / (out[col].max() - out[col].min() + 1e-9)
    out["aideom_score"] = (
        0.32 * out["GDP_2030_trillion_VND_norm"]
        + 0.22 * out["net_jobs_model_norm"]
        + 0.18 * out["emission_index_norm"]
        + 0.14 * out["cyber_risk_index_norm"]
        + 0.09 * out["dependency_index_norm"]
        + 0.05 * out["region_gini_norm"]
    )
    return out.sort_values("aideom_score", ascending=False).reset_index(drop=True)


def integration_structure_table() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Nhóm mô hình": "Dự báo vĩ mô", "Bài liên quan": "Bài 1, Bài 8", "Vai trò trong AIDEOM-VN": "Tạo nền tăng trưởng GDP, số hóa, AI và nhân lực đến 2030."},
            {"Nhóm mô hình": "Ưu tiên ngành/vùng", "Bài liên quan": "Bài 3, Bài 6", "Vai trò trong AIDEOM-VN": "Xác định ngành/vùng có năng lực hấp thụ công nghệ và nhân lực tốt."},
            {"Nhóm mô hình": "Tối ưu phân bổ", "Bài liên quan": "Bài 2, Bài 4, Bài 5, Bài 7", "Vai trò trong AIDEOM-VN": "Chuyển mục tiêu chính sách thành phân bổ ngân sách có ràng buộc."},
            {"Nhóm mô hình": "Lao động và an sinh", "Bài liên quan": "Bài 9", "Vai trò trong AIDEOM-VN": "Kiểm tra việc làm mới, việc làm nâng cấp và việc làm bị thay thế."},
            {"Nhóm mô hình": "Bất định và thích nghi", "Bài liên quan": "Bài 10, Bài 11", "Vai trò trong AIDEOM-VN": "Đánh giá chính sách trong điều kiện rủi ro, kịch bản và trạng thái thay đổi."},
            {"Nhóm mô hình": "Dashboard tích hợp", "Bài liên quan": "Bài 12", "Vai trò trong AIDEOM-VN": "Tổng hợp thành so sánh kịch bản, cảnh báo và khuyến nghị."},
        ]
    )


def decision_flow_figure(summary: pd.DataFrame) -> go.Figure:
    best = scenario_score_table(summary).iloc[0]
    labels = [
        "Vĩ mô",
        "Ngành",
        "Vùng",
        "LĐ/rủi ro",
        "Tối ưu",
        "Risk",
        "Policy",
        str(best["scenario"]),
    ]
    source = [0, 1, 2, 3, 4, 5, 6]
    target = [4, 4, 4, 5, 6, 6, 7]
    value = [3.0, 2.2, 2.4, 1.5, 3.5, 1.7, 3.2]
    colors = ["#d8e9f7", "#d8e9f7", "#d8e9f7", "#e7f4d5", "#b7d6ee", "#8fc2e6", "#2b6da3", "#1d4ed8"]
    fig = go.Figure(
        data=[
            go.Sankey(
                arrangement="fixed",
                node=dict(
                    label=labels,
                    pad=24,
                    thickness=16,
                    color=colors,
                    line=dict(color="#cbd5e1", width=1),
                    x=[0.02, 0.02, 0.02, 0.02, 0.38, 0.38, 0.68, 0.94],
                    y=[0.08, 0.30, 0.52, 0.74, 0.28, 0.66, 0.44, 0.44],
                ),
                link=dict(source=source, target=target, value=value, color=["rgba(183,214,238,0.56)"] * len(source)),
            )
        ]
    )
    fig.update_layout(title="Luồng ra quyết định: từ dữ liệu đến khuyến nghị", height=430, font=dict(size=11))
    return fig_layout(fig)


def home_page(macro: pd.DataFrame, sectors: pd.DataFrame, regions: pd.DataFrame) -> None:
    latest = macro.iloc[-1]
    st.markdown("# AIDEOM-VN")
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
    section_rule()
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
    section_rule()
    st.markdown("## Mô hình toán học")
    c1, c2 = st.columns([1.05, 1.45])
    with c1:
        st.latex(r"Y_t = A_t \cdot K_t^{\alpha} \cdot L_t^{\beta} \cdot D_t^{\gamma} \cdot AI_t^{\delta} \cdot H_t^{\theta}")
    with c2:
        st.markdown(
            "Trong mô hình này, Y là GDP; K là vốn vật chất; L là lao động; D là mức độ số hóa; "
            "AI là năng lực ứng dụng trí tuệ nhân tạo; H là nhân lực số; A là năng suất nhân tố tổng hợp."
        )
    section_rule()
    st.markdown("## Dữ liệu đầu vào")
    input_df = tfp[
        [
            "year",
            "GDP_trillion_VND",
            "K_capital_trillion_VND",
            "L_labor_million",
            "D_digital_share_pct",
            "AI_digital_firms_thousand",
            "H_trained_labor_pct",
        ]
    ].rename(
        columns={
            "year": "Năm",
            "GDP_trillion_VND": "Y_GDP",
            "K_capital_trillion_VND": "K",
            "L_labor_million": "L",
            "D_digital_share_pct": "D",
            "AI_digital_firms_thousand": "AI",
            "H_trained_labor_pct": "H",
        }
    )
    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.caption("Nguồn: bộ dữ liệu mô phỏng/tổng hợp trong AIDEOM-VN cho giai đoạn 2020-2025.")
        st.dataframe(input_df.style.format("{:,.1f}", subset=["Y_GDP", "K", "L", "D", "AI", "H"]), width="stretch", hide_index=True)
    with c2:
        fig = px.line(macro, x="year", y="GDP_trillion_VND", markers=True, title="Xu hướng GDP giai đoạn 2020-2025")
        fig.update_traces(line_color=BAR_BLUE_DARK, marker_color=BAR_BLUE_DARK)
        fig.update_layout(xaxis_title="Năm", yaxis_title="GDP")
        st.plotly_chart(fig_layout(fig, 340), width="stretch")
    section_rule()
    st.markdown("## Thiết lập hệ số mô hình")
    coeffs = pd.DataFrame(
        [
            {"Ký hiệu": "α", "Yếu tố": "Vốn vật chất K", "Hệ số": 0.33},
            {"Ký hiệu": "β", "Yếu tố": "Lao động L", "Hệ số": 0.42},
            {"Ký hiệu": "γ", "Yếu tố": "Số hóa D", "Hệ số": 0.10},
            {"Ký hiệu": "δ", "Yếu tố": "Năng lực AI", "Hệ số": 0.08},
            {"Ký hiệu": "θ", "Yếu tố": "Nhân lực số H", "Hệ số": 0.07},
        ]
    )
    st.dataframe(coeffs.style.format({"Hệ số": "{:.2f}"}), width="stretch", hide_index=True)
    section_rule()
    st.markdown("## Kết quả mô hình")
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
        section_rule()
        st.markdown("## Kết quả phân bổ tối ưu")
        metric_row(
            [
                ("Z*", f"{summary['objective']:,.2f}", None),
                ("Ngân sách dùng", f"{summary['budget_used']:,.1f}", None),
                ("Tỷ lệ AI + R&D", f"{summary['strategic_share']:.1%}", None),
                ("Shadow price B", f"{summary['shadow_budget']:.2f}", None),
            ]
        )
        fig = px.bar(alloc, x="item_label", y="allocation_trillion_VND", color="beta", title="Phân bổ LP tối ưu")
        fig.update_traces(marker_line_color=BAR_BLUE_DARK, marker_line_width=1.2)
        fig.update_layout(xaxis_title="", yaxis_title="Nghìn tỷ VND")
        st.plotly_chart(fig_layout(fig, 400), width="stretch")
        curve = budget_curve()
        fig = px.line(curve, x="budget", y="objective", markers=True, title="Đường cong Z*(B)")
        fig.update_layout(xaxis_title="B", yaxis_title="Z*")
        st.plotly_chart(fig_layout(fig, 350), width="stretch")
        st.dataframe(alloc.style.format("{:,.2f}", subset=["allocation_trillion_VND", "minimum_trillion_VND", "beta", "gdp_gain"]), width="stretch", hide_index=True)
        st.markdown("### Độ nhạy ngân sách")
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
                    "x_AI": "{:,.2f}",
                    "x_H": "{:,.2f}",
                    "x_R&D": "{:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
        st.markdown("### Ưu tiên nhân lực số")
        h_case = human_capital_priority_case()
        st.dataframe(
            h_case.style.format(
                {
                    "x3_min_human_capital": "{:,.0f}",
                    "objective_Z_star": "{:,.2f}",
                    "delta_Z_vs_base": "{:,.2f}",
                    "budget_used": "{:,.2f}",
                    "x_I": "{:,.2f}",
                    "x_AI": "{:,.2f}",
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
    raw_table, normalized = sector_tables(sectors)
    section_rule()
    st.markdown("## Dữ liệu gốc của 10 ngành")
    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.dataframe(raw_table.style.format("{:,.3f}", subset=raw_table.select_dtypes(include=np.number).columns), width="stretch", hide_index=True)
    with c2:
        norm_matrix = normalized.set_index("Ngành")
        st.markdown("### Heatmap chuẩn hóa")
        st.plotly_chart(heatmap_chart(norm_matrix, "Ma trận chuẩn hóa min-max", "Chuẩn hóa", height=390, text_format=".2f"), width="stretch")
    st.markdown("## Ma trận chuẩn hóa min-max")
    st.dataframe(normalized.style.format("{:.3f}", subset=normalized.select_dtypes(include=np.number).columns), width="stretch", hide_index=True)
    section_rule()
    st.markdown("## Xếp hạng Priority_i")
    fig = px.bar(ranked, x="priority_score", y="sector_name_vi", orientation="h", color="automation_risk_pct", title="Xếp hạng Priority_i")
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_title="Priority", yaxis_title="")
    st.plotly_chart(fig_layout(fig, 520), width="stretch")
    sens = ai_weight_sensitivity(sectors)
    rank_matrix = sens.pivot(index="sector_name_vi", columns="ai_weight", values="rank")
    st.plotly_chart(
        heatmap_chart(rank_matrix, "Heatmap thứ hạng khi thay đổi trọng số AI", "Thứ hạng", height=500, colorscale="RdYlGn_r", text_format=".0f"),
        width="stretch",
    )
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
    section_rule()
    st.markdown("## Hệ số tác động biên")
    beta_table = regional_beta_table(regions)
    c1, c2 = st.columns([1.1, 1])
    with c1:
        st.dataframe(beta_table.style.format("{:.2f}"), width="stretch")
    with c2:
        beta_long = beta_table.reset_index(names="Vùng").melt(id_vars="Vùng", var_name="Hạng mục", value_name="Hệ số β")
        fig = px.bar(beta_long, x="Vùng", y="Hệ số β", color="Hạng mục", barmode="group", title="Hệ số β theo vùng và hạng mục")
        fig.update_layout(xaxis_tickangle=-12)
        st.plotly_chart(fig_layout(fig, 360), width="stretch")
    result = solve_region_allocation_pulp(regions, budget=float(budget))
    if not result["success"]:
        st.error(result["status"])
        return
    if result.get("fairness_form") == "C5 soft fallback":
        st.warning(
            "C5 cứng của đề bất khả thi với bộ tham số hiện tại, nên dashboard hiển thị nghiệm soft-fairness có slack để phân tích phần thiếu hụt."
        )
    section_rule()
    st.markdown("## Kết quả tối ưu có ràng buộc công bằng")
    metric_row(
        [
            ("GDP gain", f"{result['gdp_gain']:,.0f}", None),
            ("Tổng slack công bằng", f"{result['fairness']['fairness_shortfall'].sum():.2f}", None),
            ("Dạng C5", str(result.get("fairness_form", "C5 hard")), None),
            ("Vùng nhận cao nhất", result["fairness"].sort_values("region_total", ascending=False).iloc[0]["region_name_vi"], None),
        ]
    )
    c1, c2 = st.columns([1.15, 1])
    with c1:
        st.markdown("### Ma trận phân bổ tối ưu 6 x 4")
        matrix = result["matrix"].copy()
        matrix["Tổng vùng"] = matrix.sum(axis=1)
        st.dataframe(matrix.style.format("{:,.1f}"), width="stretch")
    with c2:
        st.plotly_chart(heatmap_chart(result["matrix"], "Heatmap phân bổ tối ưu", "Tỷ VND", height=420, colorscale="YlGnBu", text_format=".0f"), width="stretch")
    allocation_long = result["matrix"].reset_index(names="Vùng").melt(id_vars="Vùng", var_name="Hạng mục", value_name="Ngân sách")
    fig = px.bar(
        allocation_long,
        x="Ngân sách",
        y="Vùng",
        color="Hạng mục",
        orientation="h",
        barmode="stack",
        title="Cơ cấu ngân sách theo vùng",
    )
    fig.update_layout(xaxis_title="Tỷ VND", yaxis_title="", yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_layout(fig, 390), width="stretch")
    fairness = result["fairness"]
    fairness_numeric = fairness.select_dtypes(include=np.number).columns
    st.dataframe(fairness.style.format("{:,.2f}", subset=fairness_numeric), width="stretch", hide_index=True)
    st.markdown("### So sánh solver")
    solver_compare = compare_region_solvers(regions, budget=float(budget))
    st.dataframe(solver_compare.style.format({"gdp_gain": "{:,.2f}", "fairness_shortfall": "{:,.2f}"}), width="stretch", hide_index=True)
    st.markdown("### Chi phí kinh tế của công bằng vùng miền")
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
        section_rule()
        st.markdown("## Kết quả tối ưu của kịch bản đang chọn")
        metric_row(
            [
                ("Mục tiêu", f"{summary['objective']:,.0f}", None),
                ("Chi phí", f"{summary['total_cost']:,.0f}", None),
                ("Số dự án", str(summary["selected_count"]), None),
                ("NPV/Cost", f"{summary['benefit_cost_ratio']:.2f}", None),
            ]
        )
        fig = px.bar(selected, x="code", y="benefit_npv", color="field", title="Các dự án được chọn")
        fig.update_traces(marker_line_color=BAR_BLUE_DARK, marker_line_width=1)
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
    selected_weights, selected_weight_table = topsis_weight_controls("bai6_topsis")
    ranked = topsis(regions, selected_weights)
    comparison, entropy = compare_topsis_weights(regions)
    sensitivity_values = [round(v, 2) for v in np.arange(0.10, 0.401, 0.05)]
    sensitivity, stability = topsis_ai_weight_sensitivity(regions, values=sensitivity_values, base_weights=selected_weights)
    ahp_rank, ahp_weights = ahp_topsis(regions)
    sk_rank = scikit_criteria_topsis(regions)
    section_rule()
    st.markdown("## So sánh trọng số và thứ hạng")
    c1, c2 = st.columns([1.1, 1])
    with c1:
        fig = px.bar(ranked, x="topsis_score", y="region_name_vi", orientation="h", color="ai_readiness_0_100", title="TOPSIS với trọng số đang chọn")
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_title="C*", yaxis_title="")
        st.plotly_chart(fig_layout(fig, 470), width="stretch")
    with c2:
        st.dataframe(selected_weight_table.style.format({"Trọng số nhập": "{:.2f}", "Trọng số chuẩn hóa": "{:.3f}"}), width="stretch", hide_index=True)
        st.dataframe(comparison.style.format("{:.3f}", subset=["topsis_score_expert", "topsis_score_entropy"]), width="stretch", hide_index=True)
        st.dataframe(entropy.style.format("{:.3f}", subset=["entropy_weight"]), width="stretch", hide_index=True)
    pivot = sensitivity.pivot(index="region_name_vi", columns="ai_weight", values="rank")
    score_pivot = sensitivity.pivot(index="region_name_vi", columns="ai_weight", values="topsis_score")
    comparison_rows = comparison[["region_name_vi", "topsis_rank_expert", "topsis_rank_entropy"]].merge(
        ahp_rank[["region_name_vi", "topsis_rank"]].rename(columns={"topsis_rank": "topsis_rank_ahp"}),
        on="region_name_vi",
    )
    rank_long = comparison_rows.melt(id_vars="region_name_vi", var_name="Phương pháp", value_name="Hạng")
    rank_long["Phương pháp"] = rank_long["Phương pháp"].map(
        {
            "topsis_rank_expert": "Expert",
            "topsis_rank_entropy": "Entropy",
            "topsis_rank_ahp": "AHP",
        }
    )
    fig = px.bar(rank_long, x="region_name_vi", y="Hạng", color="Phương pháp", barmode="group", title="So sánh thứ hạng giữa các phương pháp")
    fig.update_layout(xaxis_title="", yaxis_title="Hạng", xaxis_tickangle=-12)
    fig.update_yaxes(autorange="reversed", dtick=1)
    st.plotly_chart(fig_layout(fig, 430), width="stretch")
    section_rule()
    st.markdown("## Độ nhạy theo trọng số AI Readiness")
    selected_ai_weight = st.slider("w_AI để xem một lần TOPSIS cụ thể", 0.0, 1.0, float(selected_weights[TOPSIS_CRITERIA.index("ai_readiness_0_100")]), 0.01)
    ai_adjusted_weights = rescale_topsis_ai_weight(selected_ai_weight, selected_weights)
    ai_adjusted_ranked = topsis(regions, ai_adjusted_weights)
    ai_weight_table = pd.DataFrame(
        {
            "Tiêu chí": [TOPSIS_CRITERIA_LABELS.get(criterion, criterion) for criterion in TOPSIS_CRITERIA],
            "Trọng số sau khi chọn w_AI": ai_adjusted_weights,
        }
    )
    st.caption("Khi kéo w_AI, các trọng số còn lại được scale lại để tổng trọng số vẫn bằng 1.")
    c1, c2 = st.columns([1.05, 1])
    with c1:
        top_summary = (
            sensitivity[sensitivity["rank"] <= 3]
            .groupby("ai_weight", as_index=False)
            .agg(region=("region_name_vi", lambda s: ", ".join(s)))
            .rename(columns={"ai_weight": "w_AI", "region": "Top-3"})
        )
        st.dataframe(top_summary, width="stretch", hide_index=True)
        st.markdown("### Trọng số tại w_AI đang chọn")
        st.dataframe(ai_weight_table.style.format({"Trọng số sau khi chọn w_AI": "{:.3f}"}), width="stretch", hide_index=True)
    with c2:
        fig = px.line(sensitivity, x="ai_weight", y="rank", color="region_name_vi", markers=True, title="Độ nhạy thứ hạng khi thay đổi trọng số AI")
        fig.update_layout(xaxis_title="Trọng số AI Readiness", yaxis_title="Hạng")
        fig.update_yaxes(autorange="reversed", dtick=1)
        st.plotly_chart(fig_layout(fig, 390), width="stretch")
    score_chart = px.line(
        sensitivity,
        x="ai_weight",
        y="topsis_score",
        color="region_name_vi",
        markers=True,
        title="Độ nhạy điểm TOPSIS khi w_AI thay đổi 0.10-0.40",
    )
    score_chart.update_layout(xaxis_title="Trọng số AI Readiness", yaxis_title="C* TOPSIS")
    st.plotly_chart(fig_layout(score_chart, 430), width="stretch")
    current_chart = px.bar(
        ai_adjusted_ranked,
        x="topsis_score",
        y="region_name_vi",
        orientation="h",
        color="ai_readiness_0_100",
        title=f"Điểm TOPSIS tại w_AI = {selected_ai_weight:.2f}",
    )
    current_chart.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_title="C*", yaxis_title="")
    st.plotly_chart(fig_layout(current_chart, 430), width="stretch")
    st.markdown("### Kiểm tra ổn định Top-3")
    st.dataframe(stability, width="stretch", hide_index=True)
    with st.expander("Heatmap thứ hạng và điểm tổng"):
        st.plotly_chart(heatmap_chart(pivot, "Độ nhạy thứ hạng khi w_AI thay đổi 0.10-0.40", "Hạng", height=420, colorscale="RdYlGn_r", text_format=".0f"), width="stretch")
        st.plotly_chart(heatmap_chart(score_pivot, "Độ nhạy điểm TOPSIS khi w_AI thay đổi 0.10-0.40", "C*", height=420, colorscale="Blues", text_format=".3f"), width="stretch")
    with st.expander("AHP đơn giản so sánh với TOPSIS"):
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
    section_rule()
    st.markdown("## Scatter 3D của các nghiệm Pareto")
    metric_row(
        [
            ("Số nghiệm Pareto", str(len(pareto)), None),
            ("Tăng trưởng cao nhất", f"{pareto['growth_gain'].max():,.0f}", None),
            ("Compromise score tốt nhất", f"{pareto.iloc[0]['compromise_score']:.3f}", None),
            ("C5 max violation", f"{pareto['c5_max_violation'].min():.2f}", "0 nghĩa là thỏa C5 cứng."),
        ]
    )
    if "c5_feasible" in pareto.columns and not bool(pareto["c5_feasible"].any()):
        st.warning("Với bộ tham số đề hiện tại, C5 cứng không có nghiệm khả thi trong không gian C1-C6; bảng Pareto hiển thị mức vi phạm C5 để phân tích.")
    fig = px.scatter_3d(
        pareto,
        x="growth_gain",
        y="region_gini",
        z="emission_index",
        color="cyber_risk_index",
        hover_data=["compromise_score", "method", "c5_max_violation", "fairness_shortfall"],
        title="NSGA-II Pareto scatter 3D",
    )
    st.plotly_chart(fig_layout(fig, 520), width="stretch")
    st.markdown("## Parallel coordinates")
    dimensions = ["growth_gain", "region_gini", "emission_index", "cyber_risk_index", "compromise_score"]
    fig = px.parallel_coordinates(pareto[dimensions], dimensions=dimensions, color="compromise_score", color_continuous_scale="Turbo", title="Parallel coordinates các nghiệm Pareto")
    st.plotly_chart(fig_layout(fig, 500), width="stretch")
    opportunity = pareto_opportunity_cost(pareto)
    st.markdown("### Chi phí cơ hội của mục tiêu tăng trưởng")
    st.dataframe(opportunity.style.format("{:,.2f}", subset=["compromise", "growth_max", "change_pct_vs_compromise"]), width="stretch", hide_index=True)
    with st.expander("Phân bổ của nghiệm compromise tốt nhất"):
        if allocation_rows.empty or "solution" not in allocation_rows.columns:
            st.warning(
                "Môi trường local không trả được allocation detail từ pymoo nên dashboard dùng fallback Pareto để tiếp tục phân tích."
            )
        else:
            best_id = int(pareto.iloc[0]["solution"])
            best_alloc = allocation_rows[allocation_rows["solution"] == best_id]
            if best_alloc.empty:
                st.warning("Không tìm thấy allocation của nghiệm compromise tốt nhất trong bảng chi tiết.")
            else:
                st.dataframe(best_alloc, width="stretch", hide_index=True)
    st.dataframe(pareto.head(20), width="stretch", hide_index=True)


def bai8(macro: pd.DataFrame) -> None:
    page_header("Bài 8 — Tối ưu động phân bổ liên thời gian 2026-2035", "Mô hình SLSQP có callback, so sánh Bellman đệ quy, và phân tích cú sốc 2028 theo đúng đề.")
    c1, c2 = st.columns([1, 1])
    shock = c1.checkbox("Mô phỏng cú sốc 2028 làm Y giảm 8%")
    utility_label = c2.selectbox("Hàm thỏa dụng", ["Log(C)", "CRRA γ = 1.5"], index=0)
    utility = "crra" if utility_label.startswith("CRRA") else "log"
    gamma = 1.5
    paths, summary = compare_dynamic_strategies(macro, shock_2028=shock, utility=utility, gamma=gamma)
    summary = summary.sort_values("welfare", ascending=False).reset_index(drop=True)
    slsqp_path = paths[paths["strategy"] == "slsqp_optimal"].sort_values("year").copy()
    bellman_path = paths[paths["strategy"] == "bellman_dp"].sort_values("year").copy()
    slsqp_summary = summary[summary["strategy"] == "slsqp_optimal"].iloc[0]
    bellman_summary = summary[summary["strategy"] == "bellman_dp"].iloc[0]
    last = slsqp_path.iloc[-1]
    section_rule()
    st.markdown("## Kết quả tối ưu động")
    metric_row(
        [
            ("K năm 2035", fmt_number(last["K"], 2), "Vốn vật chất cuối kỳ."),
            ("D năm 2035", fmt_number(last["D"], 2), "Hạ tầng số cuối kỳ."),
            ("AI năm 2035", fmt_number(last["AI"], 2), "Năng lực AI cuối kỳ."),
            ("H năm 2035", fmt_number(last["H"], 2), "Vốn nhân lực cuối kỳ."),
        ]
    )
    metric_row(
        [
            ("Phúc lợi SLSQP", f"{slsqp_summary['welfare']:,.2f}", f"Callback: {int(slsqp_summary['callback_iterations'])} vòng"),
            ("GDP 2035", f"{slsqp_summary['GDP_2035']:,.2f}", "Sản lượng cuối kỳ"),
            ("Tiêu dùng 2035", f"{slsqp_summary['consumption_2035']:,.2f}", f"Hàm: {utility_label}"),
            ("Bellman welfare", f"{bellman_summary['welfare']:,.2f}", "Benchmark đệ quy"),
        ]
    )
    diagnostics = dynamic_path_diagnostics(slsqp_path)
    st.markdown("### Kiểm tra điều kiện mô hình")
    check_rows = pd.DataFrame(
        [
            {
                "Điều kiện": "I_K,t, I_D,t, I_AI,t, I_H,t >= 0",
                "Trạng thái": "Đạt" if diagnostics["investment_nonnegative"] else "Chưa đạt",
                "Giá trị kiểm tra": f"min I = {diagnostics['min_investment']:,.6f}",
            },
            {
                "Điều kiện": "A_t+1 = A_t(1 + phi1 D_t + phi2 AI_t + phi3 H_t)",
                "Trạng thái": "Đạt" if diagnostics["tfp_formula_ok"] else "Chưa đạt",
                "Giá trị kiểm tra": f"sai số max = {diagnostics['tfp_formula_max_error']:.2e}; tăng thấp nhất = {diagnostics['tfp_min_growth_pct']:.2f}%",
            },
            {
                "Điều kiện": "K_2035 >= K_2026",
                "Trạng thái": "Đạt" if diagnostics["terminal_K_ok"] else "Chưa đạt",
                "Giá trị kiểm tra": f"K_2035 - K_2026 = {diagnostics['terminal_K_margin']:,.2f}",
            },
            {
                "Điều kiện": "C_t + I_K,t + I_D,t + I_AI,t + I_H,t = Y_t",
                "Trạng thái": "Đạt" if diagnostics["budget_identity_ok"] else "Chưa đạt",
                "Giá trị kiểm tra": f"sai số max = {diagnostics['max_budget_abs_error']:.6f}",
            },
        ]
    )
    st.dataframe(check_rows, width="stretch", hide_index=True)
    if not bool(diagnostics["terminal_K_ok"]):
        st.warning(f"Nghiệm SLSQP hiện chưa đạt K_2035 >= K_2026 ({INITIAL_STATE['K']:,.0f}); cần tăng ràng buộc hoặc đổi bounds đầu tư.")
    c1, c2 = st.columns(2)
    with c1:
        state_fig = make_subplots(
            rows=2,
            cols=2,
            subplot_titles=("K", "D", "AI", "H"),
            horizontal_spacing=0.10,
            vertical_spacing=0.14,
        )
        for idx, (row, col, var, color) in enumerate(
            [
                (1, 1, "K", "#2b5f95"),
                (1, 2, "D", "#5f99cc"),
                (2, 1, "AI", "#8ebfe8"),
                (2, 2, "H", "#b7d6ee"),
            ]
        ):
            state_fig.add_trace(
                go.Scatter(x=slsqp_path["year"], y=slsqp_path[var], mode="lines+markers", name=var, line=dict(color=color, width=2.2), marker=dict(size=6), showlegend=idx == 0),
                row=row,
                col=col,
            )
        state_fig.update_xaxes(title_text="Năm", row=1, col=1)
        state_fig.update_xaxes(title_text="Năm", row=1, col=2)
        state_fig.update_xaxes(title_text="Năm", row=2, col=1)
        state_fig.update_xaxes(title_text="Năm", row=2, col=2)
        state_fig.update_yaxes(title_text="Giá trị", row=1, col=1)
        state_fig.update_yaxes(title_text="Giá trị", row=1, col=2)
        state_fig.update_yaxes(title_text="Giá trị", row=2, col=1)
        state_fig.update_yaxes(title_text="Giá trị", row=2, col=2)
        state_fig.update_layout(title="Quỹ đạo K, D, AI và H theo năm", height=560, legend_title_text="", showlegend=False)
        st.plotly_chart(fig_layout(state_fig, 560), width="stretch")
    with c2:
        yc_fig = px.line(
            slsqp_path,
            x="year",
            y=["Y", "C"],
            markers=True,
            title="Sản lượng và tiêu dùng",
            labels={"value": "Giá trị", "year": "Năm", "variable": "Chỉ tiêu"},
        )
        yc_fig.update_traces(line=dict(width=2.2))
        st.plotly_chart(bai8_line_layout(yc_fig, 560), width="stretch")
    st.markdown("## Cơ cấu tỷ lệ đầu tư tối ưu")
    investment_total = slsqp_path[["I_K", "I_D", "I_AI", "I_H"]].sum(axis=1).replace(0, np.nan)
    investment_share = pd.DataFrame(
        {
            "year": slsqp_path["year"],
            "Vốn vật chất": slsqp_path["I_K"] / investment_total,
            "Hạ tầng số": slsqp_path["I_D"] / investment_total,
            "AI": slsqp_path["I_AI"] / investment_total,
            "Nhân lực": slsqp_path["I_H"] / investment_total,
        }
    ).fillna(0.0)
    fig = px.bar(
        investment_share,
        x="year",
        y=["Vốn vật chất", "Hạ tầng số", "AI", "Nhân lực"],
        barmode="stack",
        title="Tỷ lệ phân bổ đầu tư theo thời gian",
        color_discrete_sequence=["#c6dbef", "#9fc3e3", "#78aed5", "#dcefc6"],
    )
    fig.update_layout(xaxis_title="Năm", yaxis_title="Tỷ lệ", legend_title_text="")
    fig.update_yaxes(range=[0, 1.0])
    st.plotly_chart(bai8_bar_layout(fig, 430), width="stretch")
    st.dataframe(
        slsqp_path[
            ["year", "investment_rate", "I_K", "I_D", "I_AI", "I_H", "Y", "C"]
        ].style.format(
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
    st.markdown("## So sánh trải đều và front-load")
    strategy_compare = summary[summary["strategy"].isin(["balanced", "front_load"])].copy()
    strategy_compare = strategy_compare.sort_values("welfare", ascending=False)
    winner = strategy_compare.iloc[0]
    st.info(f"Chiến lược có phúc lợi cao hơn trong hai lựa chọn này là {winner['strategy_name']} ({winner['welfare']:,.2f}).")
    fig = px.bar(strategy_compare, x="strategy_name", y="welfare", title="Welfare tổng của hai chiến lược yêu cầu ở câu 8.3.4", color="strategy_name")
    fig.update_layout(xaxis_title="", yaxis_title="Welfare")
    st.plotly_chart(fig_layout(fig, 360), width="stretch")
    st.dataframe(
        strategy_compare[["strategy_name", "welfare", "GDP_2035", "consumption_2035", "solver_success"]].style.format(
            {
                "welfare": "{:,.2f}",
                "GDP_2035": "{:,.2f}",
                "consumption_2035": "{:,.2f}",
                "solver_success": "{:.0f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.markdown("## So sánh SLSQP với Bellman đệ quy")
    benchmark_compare = summary[summary["strategy"].isin(["slsqp_optimal", "bellman_dp"])].copy()
    fig = px.bar(benchmark_compare, x="strategy_name", y="welfare", title="Welfare: SLSQP vs Bellman", color="strategy_name")
    fig.update_layout(xaxis_title="", yaxis_title="Welfare")
    st.plotly_chart(fig_layout(fig, 360), width="stretch")
    st.dataframe(
        benchmark_compare[["strategy_name", "welfare", "GDP_2035", "consumption_2035", "solver_success", "solver_message"]].style.format(
            {
                "welfare": "{:,.2f}",
                "GDP_2035": "{:,.2f}",
                "consumption_2035": "{:,.2f}",
                "solver_success": "{:.0f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    with st.expander("Đường đi Bellman"):
        bellman_rows = bellman_path[["year", "bellman_action", "investment_rate", "I_K", "I_D", "I_AI", "I_H", "Y", "C"]].copy()
        fig = px.bar(
            bellman_rows,
            x="year",
            y=["I_K", "I_D", "I_AI", "I_H"],
            title="Bellman DP — phân bổ đầu tư theo năm",
            barmode="stack",
            hover_data=["bellman_action", "investment_rate"],
        )
        fig.update_layout(xaxis_title="", yaxis_title="Đầu tư", legend_title_text="")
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
        base_paths, base_summary = compare_dynamic_strategies(macro, shock_2028=False, utility=utility, gamma=gamma)
        shock_compare = summary[["strategy", "strategy_name", "welfare", "GDP_2035", "consumption_2035"]].merge(
            base_summary[["strategy", "welfare", "GDP_2035", "consumption_2035"]],
            on="strategy",
            suffixes=("_shock", "_base"),
        )
        shock_compare["delta_welfare"] = shock_compare["welfare_shock"] - shock_compare["welfare_base"]
        shock_compare["delta_GDP_2035"] = shock_compare["GDP_2035_shock"] - shock_compare["GDP_2035_base"]
        shock_compare["delta_C_2035"] = shock_compare["consumption_2035_shock"] - shock_compare["consumption_2035_base"]
        st.markdown("## Phân tích cú sốc 2028")
        st.dataframe(
            shock_compare.style.format(
                {
                    "welfare_shock": "{:,.2f}",
                    "welfare_base": "{:,.2f}",
                    "delta_welfare": "{:,.2f}",
                    "GDP_2035_shock": "{:,.2f}",
                    "GDP_2035_base": "{:,.2f}",
                    "delta_GDP_2035": "{:,.2f}",
                    "consumption_2035_shock": "{:,.2f}",
                    "consumption_2035_base": "{:,.2f}",
                    "delta_C_2035": "{:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
        adjustment = shock_adjustment_analysis(macro, utility=utility, gamma=gamma, base_paths=base_paths, shock_paths=paths)
        focus_adjustment = adjustment[adjustment["strategy"] == "slsqp_optimal"].copy()
        fig = px.line(
            focus_adjustment[focus_adjustment["variable"].isin(["I_K", "I_D", "I_AI", "I_H", "investment_rate"])],
            x="year",
            y="delta_pct",
            color="variable",
            markers=True,
            title="Điều chỉnh sau cú sốc 2028 của nghiệm SLSQP",
        )
        fig.update_layout(xaxis_title="", yaxis_title="Delta % so với baseline", legend_title_text="")
        st.plotly_chart(fig_layout(fig, 460), width="stretch")
        st.dataframe(
            focus_adjustment.style.format(
                {
                    "base": "{:,.2f}",
                    "shock": "{:,.2f}",
                    "delta": "{:,.2f}",
                    "delta_pct": "{:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    st.dataframe(summary.style.format("{:,.2f}", subset=summary.select_dtypes(include=np.number).columns), width="stretch", hide_index=True)


def bai9(sectors: pd.DataFrame) -> None:
    page_header("Bài 9 — Lao động & AI", "PuLP/CBC tối đa hóa NetJob, Sankey nhóm dễ tổn thương và Markov chain M4.")
    c1, c2 = st.columns(2)
    cap = c1.slider("Trần đầu tư mỗi ngành", 3000, 10000, 6500, 500)
    apply_displaced_cap = c2.checkbox("Ràng buộc DisplacedJob <= 5% lao động", value=True)
    result, summary = solve_labor_allocation(sectors, sector_cap=float(cap), max_displaced_share=0.05 if apply_displaced_cap else None)
    if not summary["success"]:
        st.error(summary["status"])
        return
    section_rule()
    st.markdown("## Phân bổ tối ưu")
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
    allocation_long = result.melt(
        id_vars="sector_name_vi",
        value_vars=["x_AI_trillion_VND", "x_H_trillion_VND"],
        var_name="Hạng mục",
        value_name="Ngân sách",
    )
    allocation_long["Hạng mục"] = allocation_long["Hạng mục"].map(
        {
            "x_AI_trillion_VND": "Đầu tư AI",
            "x_H_trillion_VND": "Đào tạo lại",
        }
    )
    fig = px.bar(
        allocation_long,
        x="Ngân sách",
        y="sector_name_vi",
        color="Hạng mục",
        orientation="h",
        barmode="stack",
        title="Cơ cấu đầu tư AI và đào tạo lại",
    )
    fig.update_layout(xaxis_title="Tỷ VND", yaxis_title="", yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_layout(fig, 430), width="stretch")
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
    st.info(f"Khi x_AI ngành chế biến chế tạo đạt trần {cap:,.0f}: x_H >= {max_ai_threshold['x_H_required']:,.1f} tỷ VND.")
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
    section_rule()
    st.markdown("## Cây kịch bản và tham số mô hình")
    scenario_table, beta_table = stochastic_tables()
    c1, c2, c3 = st.columns(3)
    first_budget = c1.number_input("Ngân sách giai đoạn 1", min_value=10000, max_value=100000, value=65000, step=5000)
    recourse_budget = c2.number_input("Ngân sách điều chỉnh mỗi kịch bản", min_value=1000, max_value=30000, value=15000, step=1000)
    penalty = c3.number_input("Hệ số phạt vượt dự phòng", min_value=0.0, max_value=1.0, value=0.15, step=0.05)
    c1, c2 = st.columns([1.1, 1])
    with c1:
        st.markdown("### Điều chỉnh kịch bản")
        st.dataframe(scenario_table.style.format({"Tăng trưởng TG (%)": "{:.1f}", "FDI (tỷ USD/năm)": "{:.1f}", "Xuất khẩu VN tăng (%)": "{:.1f}", "Xác suất": "{:.2f}"}), width="stretch", hide_index=True)
        st.caption(f"Tổng xác suất sau chuẩn hóa: {scenario_table['Xác suất'].sum():.2f}")
    with c2:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_bar(x=scenario_table["Kịch bản"], y=scenario_table["Xác suất"], name="Xác suất", marker_color=BAR_BLUE)
        fig.add_scatter(x=scenario_table["Kịch bản"], y=scenario_table["Tăng trưởng TG (%)"], name="Tăng trưởng TG", mode="lines+markers", marker_color=BAR_BLUE_DARK, secondary_y=True)
        fig.update_layout(title="Xác suất và tăng trưởng thế giới")
        fig.update_yaxes(title_text="Xác suất", secondary_y=False)
        fig.update_yaxes(title_text="Tăng trưởng TG", secondary_y=True)
        st.plotly_chart(fig_layout(fig, 360), width="stretch")
    st.markdown("## Hệ số hiệu quả đầu tư theo kịch bản")
    c1, c2 = st.columns([1.05, 1])
    with c1:
        st.dataframe(beta_table.style.format("{:.2f}"), width="stretch")
    with c2:
        st.plotly_chart(heatmap_chart(beta_table.drop(columns=["Cơ bản"]), "Hiệu quả đầu tư theo kịch bản", "β", height=360, colorscale="Blues", text_format=".2f"), width="stretch")
    first, recourse, summary = solve_stochastic_program(
        first_budget=float(first_budget),
        recourse_budget=float(recourse_budget),
        penalty_rate=float(penalty),
    )
    section_rule()
    st.markdown("## Kết quả stochastic programming")
    metric_row(
        [
            ("SP objective", f"{summary['objective']:,.0f}", None),
            ("EVPI", f"{summary['EVPI']:,.0f}", None),
            ("VSS", f"{summary['VSS']:,.0f}", None),
            ("Penalty kỳ vọng", f"{summary['expected_penalty_cost']:,.0f}", None),
        ]
    )
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(first, x="item_label", y="first_stage_budget", color="base_beta", title="First-stage allocation")
        st.plotly_chart(fig_layout(fig, 390), width="stretch")
    with c2:
        pivot = recourse.pivot_table(index="scenario_name", columns="item_label", values="recourse_budget")
        st.plotly_chart(heatmap_chart(pivot, "Recourse theo kịch bản", "Tỷ VND", height=390, colorscale="Blues", text_format=".0f"), width="stretch")
    st.caption(f"Solver status: {summary['status']}")
    st.caption(f"Solver used: {summary['solver']}")
    det = deterministic_scenario_solutions(first_budget=float(first_budget), recourse_budget=float(recourse_budget), penalty_rate=float(penalty))
    ev = expected_value_solution(first_budget=float(first_budget), recourse_budget=float(recourse_budget), penalty_rate=float(penalty))
    regret = robust_regret_solution(
        grid_step=5000.0,
        first_budget=float(first_budget),
        recourse_budget=float(recourse_budget),
        penalty_rate=float(penalty),
    ).head(10)
    c1, c2, c3 = st.columns(3)
    c1.metric("EV deterministic objective", f"{ev['expected_value_objective']:,.0f}")
    c2.metric("EV evaluated under uncertainty", f"{ev['objective_under_uncertainty']:,.0f}")
    c3.metric("Best robust max regret", f"{regret.iloc[0]['max_regret']:,.0f}")
    st.markdown("### Deterministic từng kịch bản")
    st.dataframe(
        det.style.format(
            {"objective": "{:,.0f}", "x_I": "{:,.0f}", "x_D": "{:,.0f}", "x_AI": "{:,.0f}", "x_H": "{:,.0f}", "penalty_cost": "{:,.0f}"}
        ),
        width="stretch",
        hide_index=True,
    )
    st.markdown("### Robust regret search")
    st.dataframe(regret.style.format("{:,.0f}", subset=["x_I", "x_D", "x_AI", "x_H", "max_regret", "mean_regret"]), width="stretch", hide_index=True)
    st.dataframe(recourse, width="stretch", hide_index=True)


def bai11() -> None:
    page_header("Bài 11 — Q-learning RL", "MDP 81 trạng thái, 5 hành động chính sách, huấn luyện tabular Q-learning.")
    st.markdown(
        """
        <div class="rl-model-strip">
          <span class="rl-chip rl-chip-accent">Cấp độ khó</span>
          <span class="rl-chip">RL tabular</span>
          <span class="rl-chip">81 trạng thái x 5 hành động</span>
        </div>
        <div class="rl-formula">
          MDP: trạng thái = (GDP_growth, D, AI, Unemployment_risk) × 3 mức = 81 trạng thái.<br>
          5 hành động: a0 truyền thống · a1 cân bằng · a2 số hóa nhanh · a3 AI dẫn dắt · a4 bao trùm.<br>
          Reward: R = w1ΔGDP - w2ΔU - w3CyberRisk - w4Emission, w = (0.40, 0.25, 0.20, 0.15).
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown("## Tham số huấn luyện")
        c1, c2, c3, c4 = st.columns([1.05, 1.05, 1.05, 0.95])
        episodes = c1.slider("Số episode", 1000, 10000, 3000, 500)
        learning_rate = c2.slider("α (learning rate)", 0.01, 0.30, 0.10, 0.01)
        discount = c3.slider("γ (discount)", 0.70, 0.99, 0.95, 0.01)
        seed = int(c4.number_input("Seed", min_value=0, max_value=9999, value=42, step=1))
        retrain = st.button("Train Q-learning", type="primary")
    if retrain:
        cached_q_learning.clear()

    q, curve, policy = cached_q_learning(
        episodes=episodes,
        learning_rate=learning_rate,
        discount=discount,
        seed=seed,
        epsilon_decay_episodes=10000,
    )
    mean_reward_100 = float(curve.tail(min(100, len(curve)))["total_reward"].mean())
    st.markdown(f"<div class='rl-success'>Done. Mean reward 100 ep cuối: {mean_reward_100:.2f}</div>", unsafe_allow_html=True)

    st.markdown("## Learning curve")
    smooth_curve = curve[["episode", "total_reward"]].copy()
    smooth_curve["smoothed"] = smooth_curve["total_reward"].rolling(100, min_periods=1).mean()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=curve["episode"],
            y=curve["total_reward"],
            mode="lines",
            name="Per-episode",
            line=dict(color="rgba(100,116,139,0.22)", width=1),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=smooth_curve["episode"],
            y=smooth_curve["smoothed"],
            mode="lines",
            name="Smoothed",
            line=dict(color="#e84f7a", width=3),
        )
    )
    fig.update_layout(title="Learning curve", xaxis_title="", yaxis_title="Reward", legend_title="")
    st.plotly_chart(rl_curve_layout(fig, 430), width="stretch")

    section_rule()
    st.markdown("## Kết quả huấn luyện")
    metric_row(
        [
            ("Số trạng thái", "81", "Tổng số trạng thái MDP."),
            ("Số hành động", "5", "Số policy có thể chọn."),
            ("Reward trung bình cuối", f"{curve.tail(500)['total_reward'].mean():.3f}", "Trung bình 500 episode cuối."),
            ("Epsilon cuối", f"{curve.iloc[-1]['epsilon']:.3f}", "Mức khám phá cuối huấn luyện."),
        ]
    )
    baseline = pd.DataFrame(
        {
            "policy": ["π* Q-learning", "Rule a1 cân bằng", "Rule a3 AI dẫn dắt", "Random"],
            "reward": [evaluate_q_policy(q), evaluate_fixed_policy(1), evaluate_fixed_policy(3), evaluate_random_policy()],
        }
    )
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(
            baseline.sort_values("reward"),
            x="reward",
            y="policy",
            orientation="h",
            color="reward",
            title="So sánh π* với rule-based",
            color_continuous_scale=["#fee2e2", "#e84f7a"],
        )
        fig.update_layout(xaxis_title="Reward tích lũy", yaxis_title="", coloraxis_showscale=False)
        st.plotly_chart(fig_layout(fig, 390), width="stretch")
    with c2:
        counts = all_state_policy_counts(q)
        fig = px.bar(
            counts,
            x="Số trạng thái",
            y="action",
            orientation="h",
            color="Số trạng thái",
            title="Tần suất hành động trong 81 trạng thái",
            color_continuous_scale=["#dbeafe", BAR_BLUE_DARK],
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, yaxis_title="", coloraxis_showscale=False)
        st.plotly_chart(fig_layout(fig, 390), width="stretch")

    c1, c2 = st.columns([1.2, 0.9])
    with c1:
        st.markdown("## Bản đồ chính sách học được")
        policy_grid = q_policy_grid(q)
        st.dataframe(policy_grid.style.format({"Q*": "{:.3f}"}), width="stretch", hide_index=True)
    with c2:
        st.markdown("## Trạng thái đại diện")
        st.dataframe(policy.style.format({"q_value": "{:.3f}"}), width="stretch", hide_index=True)
        st.dataframe(baseline.style.format({"reward": "{:.3f}"}), width="stretch", hide_index=True)
    with st.expander("DQN stable-baselines3, 2 hidden layers x 64"):
        run_dqn = st.checkbox("Chạy DQN demo nhanh", value=False)
        if run_dqn:
            dqn = cached_dqn(1500)
            if dqn.get("available"):
                st.success(str(dqn["status"]))
                st.metric("Mean reward", f"{float(dqn['mean_reward']):.2f}")
            else:
                st.warning(str(dqn["status"]))
                st.caption("Cài stable-baselines3/torch trong môi trường chạy app để bật phần DQN mở rộng.")
        else:
            st.caption("Bật checkbox để train DQN demo. Tabular Q-learning là phần bắt buộc của đề.")


def bai12(macro: pd.DataFrame, sectors: pd.DataFrame, regions: pd.DataFrame, vietnam_geojson: dict) -> None:
    page_header("Bài 12 — AIDEOM tích hợp", "Tích hợp M1-M6: dự báo, readiness, phân bổ, lao động, rủi ro và dashboard ra quyết định.")
    t1, t2, t3, t4, s1, s2, s3, s4, s5, t9 = st.tabs(["Tổng quan (M1-M2)", "Phân bổ (M3)", "Rủi ro (M4-M5)", "RL (M6)", "S1", "S2", "S3", "S4", "S5", "Test 2030"])
    paths, summary, s5_shares = integrated_scenario_summary(macro, sectors, regions)
    map_ready = readiness_map_table(regions)
    with t1:
        section_rule()
        st.markdown("## Bức tranh tích hợp AIDEOM-VN")
        scored = scenario_score_table(summary)
        best = scored.iloc[0]
        metric_row(
            [
                ("Kịch bản tốt nhất", f"{best['scenario']}. {best['scenario_name']}", "Theo AIDEOM score hiện tại."),
                ("GDP 2030 cao nhất", fmt_number(summary["GDP_2030_trillion_VND"].max(), 0), "Nghìn tỷ VND theo mô phỏng."),
                ("NetJob cao nhất", fmt_number(summary["net_jobs_model"].max(), 0), "Việc làm ròng theo mô hình."),
                ("Rủi ro thấp nhất", fmt_number(summary[["emission_index", "cyber_risk_index", "dependency_index"]].mean(axis=1).min(), 1), "Trung bình ba thước đo rủi ro."),
            ]
        )
        c1, c2 = st.columns([1.15, 1])
        with c1:
            st.markdown("### Cấu trúc tích hợp")
            st.dataframe(integration_structure_table(), width="stretch", hide_index=True)
        with c2:
            st.markdown("### Luồng ra quyết định")
            st.plotly_chart(decision_flow_figure(summary), width="stretch")
        st.dataframe(
            scored[
                [
                    "scenario",
                    "scenario_name",
                    "aideom_score",
                    "GDP_2030_trillion_VND",
                    "net_jobs_model",
                    "emission_index",
                    "cyber_risk_index",
                    "dependency_index",
                ]
            ].style.format("{:,.3f}", subset=["aideom_score", "GDP_2030_trillion_VND", "net_jobs_model", "emission_index", "cyber_risk_index", "dependency_index"]),
            width="stretch",
            hide_index=True,
        )
        section_rule()
        bai1(macro)
        section_rule()
        st.markdown("## M2 — Đánh giá sẵn sàng số")
        c1, c2 = st.columns([1.1, 1])
        with c1:
            boundary_layer = pd.DataFrame(
                {
                    "NAME": ["Vietnam"],
                    "boundary_score": [float(map_ready["digital_ai_readiness_score"].mean())],
                }
            )
            fig = px.choropleth_map(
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
                map_style="carto-positron",
                title="Bản đồ Digital Index + AI Readiness trên GeoJSON Việt Nam",
                color_continuous_scale="Viridis",
            )
            fig.add_trace(
                px.scatter_map(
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
            st.plotly_chart(fig_layout(fig), width="stretch")
            with st.expander("GeoJSON đang dùng"):
                st.json({"file": "data/vietnam.geojson", "features": len(vietnam_geojson.get("features", []))})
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
            row_table = pd.DataFrame(
                {
                    "Chỉ tiêu": row.index.astype(str),
                    "Giá trị": row.map(lambda value: f"{value:,.4f}" if isinstance(value, (int, float, np.integer, np.floating)) else str(value)).to_numpy(),
                }
            )
            st.dataframe(row_table, width="stretch", hide_index=True)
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


def sidebar_nav() -> str:
    st.sidebar.markdown("### VN AIDEOM-VN")
    st.sidebar.markdown("<span class='muted'>Mô hình ra quyết định phát triển kinh tế VN trong kỉ nguyên AI</span>", unsafe_allow_html=True)
    st.sidebar.markdown("---")
    options = {
        "Trang chủ": "home",
        "Bài 1 - Cobb-Douglas": "bai1",
        "Bài 2 - LP ngân sách": "bai2",
        "Bài 3 - Priority Index": "bai3",
        "Bài 4 - Regional LP": "bai4",
        "Bài 5 - MIP dự án": "bai5",
        "Bài 6 - TOPSIS vùng": "bai6",
        "Bài 7 - NSGA-II Pareto": "bai7",
        "Bài 8 - Tối ưu động": "bai8",
        "Bài 9 - AI và lao động": "bai9",
        "Bài 10 - Stochastic Programming": "bai10",
        "Bài 11 - Q-learning": "bai11",
        "Bài 12 - AIDEOM-VN tích hợp": "bai12",
    }
    labels = list(options.keys())
    route_from_url = urlparse(getattr(st.context, "url", "") or "").path.strip("/").split("/")[-1]
    default_page = route_from_url if route_from_url in options.values() else "home"
    default_index = list(options.values()).index(default_page)
    label = st.sidebar.radio("Điều hướng", labels, index=default_index, label_visibility="collapsed")
    st.sidebar.markdown("---")
    st.sidebar.caption("Dữ liệu: NSO, MoST, MIC, MPI, WB, GII 2025")
    return options[label]


def main() -> None:
    inject_css()
    macro, sectors, regions, vietnam_geojson = load_all()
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


if __name__ == "__main__":
    main()
