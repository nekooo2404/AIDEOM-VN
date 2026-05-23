"""Shared parameters for the AIDEOM-VN teaching prototype."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


DATA_FILES = {
    "macro": "vietnam_macro_2020_2025.csv",
    "sectors": "vietnam_sectors_2024.csv",
    "regions": "vietnam_regions_2024.csv",
    "priorities": "vietnam_priorities.csv",
    "geojson": "vietnam.geojson",
}

PRODUCTION_COEFFICIENTS = {
    "K": 0.33,
    "L": 0.42,
    "D": 0.10,
    "AI": 0.08,
    "H": 0.07,
}

PRODUCTION_SUPPORT_SERIES = {
    "K": np.array([16500, 17800, 19600, 21300, 23500, 25900], dtype=float),
    "L": np.array([53.6, 50.5, 51.7, 52.4, 52.9, 53.4], dtype=float),
    "D": np.array([12.0, 12.7, 14.3, 16.5, 18.3, 19.5], dtype=float),
    "AI": np.array([55.6, 60.2, 65.4, 67.0, 73.8, 80.1], dtype=float),
    "H": np.array([24.1, 26.1, 26.2, 27.0, 28.4, 29.2], dtype=float),
}

SECTOR_NAME_VI = {
    "Agriculture-Forestry-Fishery": "Nông-lâm-thủy sản",
    "Manufacturing": "Chế biến chế tạo",
    "Construction": "Xây dựng",
    "Mining": "Khai khoáng",
    "Wholesale-Retail": "Bán buôn-bán lẻ",
    "Finance-Banking-Insurance": "Tài chính-ngân hàng",
    "Logistics-Transport-Warehousing": "Logistics-vận tải",
    "Information-Communication-IT": "CNTT-truyền thông",
    "Education-Training": "Giáo dục-đào tạo",
    "Healthcare": "Y tế",
}

REGION_CODES = ["NMM", "RRD", "NCC", "CH", "SE", "MD"]
REGION_NAME_VI = {
    "Northern Midlands and Mountains": "Trung du miền núi phía Bắc",
    "Red River Delta": "Đồng bằng sông Hồng",
    "North Central and South Central Coast": "Bắc Trung Bộ và Duyên hải miền Trung",
    "Central Highlands": "Tây Nguyên",
    "Southeast": "Đông Nam Bộ",
    "Mekong Delta": "Đồng bằng sông Cửu Long",
}

ITEMS = ["I", "D", "AI", "H"]
ITEM_LABELS = {
    "I": "Hạ tầng số",
    "D": "Chuyển đổi số DN",
    "AI": "Năng lực AI",
    "H": "Nhân lực số",
}

BETA_MATRIX = np.array(
    [
        [1.15, 0.85, 0.55, 1.30],
        [0.95, 1.25, 1.40, 1.05],
        [1.05, 0.95, 0.85, 1.15],
        [1.20, 0.75, 0.45, 1.35],
        [0.90, 1.30, 1.55, 1.00],
        [1.10, 0.85, 0.65, 1.25],
    ],
    dtype=float,
)

PARETO_ENVIRONMENT = {
    "emission": np.array([0.42, 0.55, 0.48, 0.32, 0.62, 0.38], dtype=float),
    "cyber_risk": np.array([0.18, 0.45, 0.28, 0.12, 0.52, 0.22], dtype=float),
    "risk_reduction": np.array([0.32, 0.28, 0.30, 0.35, 0.25, 0.30], dtype=float),
}


@dataclass(frozen=True)
class ScenarioPolicy:
    code: str
    name: str
    description: str
    shares: tuple[float, float, float, float]


SCENARIO_POLICIES = [
    ScenarioPolicy(
        "S1",
        "Truyền thống",
        "Tập trung vốn vật chất, FDI, hạ tầng truyền thống và xuất khẩu.",
        (0.70, 0.10, 0.10, 0.10),
    ),
    ScenarioPolicy(
        "S2",
        "Số hóa nhanh",
        "Đẩy mạnh chính phủ số, doanh nghiệp số và thanh toán số.",
        (0.25, 0.45, 0.15, 0.15),
    ),
    ScenarioPolicy(
        "S3",
        "AI dẫn dắt",
        "Ưu tiên AI, dữ liệu lớn, bán dẫn và trung tâm dữ liệu.",
        (0.20, 0.20, 0.45, 0.15),
    ),
    ScenarioPolicy(
        "S4",
        "Bao trùm số",
        "Ưu tiên vùng yếu, SME, giáo dục số và nông nghiệp số.",
        (0.30, 0.20, 0.10, 0.40),
    ),
]

PROJECTS = [
    ("P1", "Trung tâm dữ liệu quốc gia Hòa Lạc", "Hạ tầng", 12000, 21500, 8500, 3500),
    ("P2", "Trung tâm dữ liệu quốc gia phía Nam", "Hạ tầng", 11500, 20800, 7500, 4000),
    ("P3", "Hệ thống 5G phủ sóng toàn quốc", "Hạ tầng", 18000, 32500, 12000, 6000),
    ("P4", "Hệ thống định danh điện tử VNeID 2.0", "Chính phủ số", 4500, 9200, 3500, 1000),
    ("P5", "Cổng dịch vụ công quốc gia v3", "Chính phủ số", 3200, 6800, 2500, 700),
    ("P6", "Y tế số quốc gia", "Y tế số", 5800, 11400, 4000, 1800),
    ("P7", "Giáo dục số K-12 toàn quốc", "Giáo dục", 6500, 12200, 4500, 2000),
    ("P8", "Trung tâm AI quốc gia + supercomputing", "AI", 15000, 28500, 9000, 6000),
    ("P9", "Sandbox tài chính số", "Tài chính số", 2500, 5800, 1800, 700),
    ("P10", "Logistics thông minh + cảng biển số", "Logistics", 7200, 13800, 5000, 2200),
    ("P11", "Nông nghiệp số ĐBSCL", "Nông nghiệp", 4800, 8500, 3500, 1300),
    ("P12", "Đào tạo 50.000 kỹ sư AI/bán dẫn", "Nhân lực", 8500, 16200, 5500, 3000),
    ("P13", "Khu CN bán dẫn Bắc Ninh - Bắc Giang", "Bán dẫn", 20000, 35000, 13000, 7000),
    ("P14", "An ninh mạng quốc gia", "An ninh", 3800, 7500, 2800, 1000),
    ("P15", "Open Data + dữ liệu mở quốc gia", "Dữ liệu", 1500, 3800, 1200, 300),
]

LABOR_PARAMETERS = {
    "include_sector_names": [
        "Agriculture-Forestry-Fishery",
        "Manufacturing",
        "Construction",
        "Wholesale-Retail",
        "Finance-Banking-Insurance",
        "Logistics-Transport-Warehousing",
        "Information-Communication-IT",
        "Education-Training",
    ],
    "risk": np.array([18, 42, 25, 38, 52, 35, 28, 22], dtype=float) / 100,
    "a1": np.array([8.5, 32.5, 12.8, 22.4, 45.8, 28.5, 62.5, 18.5], dtype=float),
    "a2": np.array([12.0, 18.5, 8.5, 15.2, 12.5, 16.8, 15.0, 22.0], dtype=float),
    "b1": np.array([45.0, 28.0, 35.0, 32.0, 22.0, 30.0, 20.0, 55.0], dtype=float),
    "c1": np.array([5.2, 62.4, 18.5, 48.2, 72.5, 42.8, 32.5, 12.5], dtype=float),
    "d1": np.array([50.0, 32.0, 42.0, 38.0, 26.0, 36.0, 24.0, 62.0], dtype=float),
}

STOCHASTIC_SCENARIOS = {
    "s1": {"name": "Lạc quan", "prob": 0.30, "growth_world": 3.5, "fdi": 32.0, "export_growth": 12.0},
    "s2": {"name": "Cơ sở", "prob": 0.45, "growth_world": 2.8, "fdi": 27.0, "export_growth": 8.0},
    "s3": {"name": "Bi quan", "prob": 0.20, "growth_world": 1.5, "fdi": 20.0, "export_growth": 3.0},
    "s4": {"name": "Khủng hoảng", "prob": 0.05, "growth_world": 0.2, "fdi": 12.0, "export_growth": -5.0},
}

STOCHASTIC_BETA_BASE = np.array([1.00, 1.10, 1.25, 0.95], dtype=float)
STOCHASTIC_BETA_SCENARIO = np.array(
    [
        [1.25, 1.35, 1.55, 1.05],
        [1.00, 1.10, 1.25, 0.95],
        [0.75, 0.85, 0.90, 1.00],
        [0.40, 0.50, 0.55, 1.10],
    ],
    dtype=float,
)
