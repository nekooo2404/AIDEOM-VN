# AIDEOM-VN

Nguyên mẫu Streamlit/Docker cho đề cuối kỳ môn **Các mô hình ra quyết định**. Dự án bám theo file đề bài trong `docs/de_bai_cuoi_ki.md`, dùng dữ liệu Việt Nam 2020-2025 và triển khai 12 bài toán từ Cobb-Douglas, LP/MIP, TOPSIS, NSGA-II, tối ưu động, stochastic programming đến Q-learning.

## Thành phần chính

- `src/aideom_vn/m1_forecast.py` ... `m5_risk.py`: 5 module độc lập cho rubric Bài 12, có docstring và unit test.
- `src/aideom_vn/production.py`: Cobb-Douglas mở rộng, TFP, MAPE, forecast GDP 2030, VAR(1) ridge mở rộng và 5 kịch bản S1-S5.
- `src/aideom_vn/readiness.py`: Priority ngành, TOPSIS vùng, entropy weights, AHP, `scikit-criteria`, sensitivity `w_AI=0.10-0.40`, so sánh trọng số tăng trưởng/bao trùm.
- `src/aideom_vn/simple_lp.py`: Bài 2 bằng PuLP/CBC, SciPy cross-check và dual values.
- `src/aideom_vn/allocation.py`: Bài 4 PuLP/CBC + CVXPY + SciPy, Bài 5 MIP PuLP/CBC, case ngân sách 100.000 tỷ, case bắt buộc P1+P2 và M3 phân bổ vùng-thời gian.
- `src/aideom_vn/dynamic.py`: Bài 8 mô phỏng động 2026-2035, nghiệm tối ưu SLSQP và phân tích điều chỉnh sau cú sốc 2028.
- `src/aideom_vn/labor.py`: Bài 9 PuLP/CBC tối ưu NetJob, ràng buộc `DisplacedJob <= 5%`, ngưỡng đào tạo khi AI tối đa, Sankey và Markov chain.
- `src/aideom_vn/risk.py`: Bài 7 pymoo NSGA-II 24 biến/4 mục tiêu, scatter 3D, parallel coordinates, opportunity cost; Bài 10 Pyomo/CBC hoặc GLPK, EV, SP, VSS, EVPI, robust regret.
- `src/aideom_vn/rl_policy.py`: Bài 11 `gymnasium.Env`, Q-learning 10.000 episodes, so sánh chính sách `pi*`, `a1`, `a3`, random và DQN stable-baselines3.
- `src/aideom_vn/scenario.py`: Bài 12 tích hợp M1-M6, bản đồ Digital Index + AI Readiness dùng `data/vietnam.geojson`, 5 kịch bản rubric, NetJob model theo PuLP/CBC và RL policy summary.
- `app.py`: dashboard Streamlit nền trắng, sidebar điều hướng, các tab Bài 1-12, tab RL trong Bài 12 và 5 tab riêng S1-S5.

## Chạy bằng Docker

```powershell
docker compose up --build
```

Docker Compose bật `AIDEOM_STRICT_SOLVERS=1`; nếu Pyomo/CBC-GLPK, pymoo hoặc scikit-criteria không chạy được thì app/test báo lỗi ngay.

Mở dashboard tại:

```text
http://localhost:8501
```

Hoặc dùng Docker thuần:

```powershell
docker build -t aideom-vn .
docker run --rm -p 8501:8501 aideom-vn
```

## Chạy local không Docker

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

## Kiểm thử

```powershell
$env:PYTHONPATH="src"
pytest -q
```

## Dữ liệu

Các file CSV nằm trong `data/`:

- `vietnam_macro_2020_2025.csv`
- `vietnam_sectors_2024.csv`
- `vietnam_regions_2024.csv`
- `vietnam_priorities.csv`
- `vietnam.geojson`

## Tài liệu nộp kèm

- Báo cáo 25 trang: `reports/AIDEOM_VN_25_PAGE_REPORT.md`
- Slide 15 trang: `reports/AIDEOM_VN_15_SLIDES.md`
- Kịch bản video demo 3-5 phút: `reports/VIDEO_DEMO_SCRIPT_3_5_MIN.md`
- Báo cáo tóm tắt: `reports/REPORT.md`

## Liêm chính học thuật

Báo cáo có mục khai báo sử dụng AI. AI được dùng để hỗ trợ rà soát yêu cầu, gợi ý cấu trúc code, kiểm thử và biên tập; nhóm thực hiện chịu trách nhiệm kiểm chứng dữ liệu, mô hình và kết quả.
