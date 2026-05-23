# AIDEOM-VN - Slide 15 trang

## Slide 1 - Tên đề tài
AIDEOM-VN: AI-Driven Decision Optimization Model for Vietnam.

## Slide 2 - Mục tiêu
Giải 12 bài toán ra quyết định và tích hợp vào dashboard chính sách.

## Slide 3 - Dữ liệu
Macro 2020-2025, 10 ngành 2024, 6 vùng 2024, file tự sinh `vietnam_priorities.csv`.

## Slide 4 - Kiến trúc
Streamlit, Plotly, PuLP, CVXPY, scikit-criteria, pymoo, Pyomo, Gymnasium, stable-baselines3, Docker, pytest; Bài 12 nối M1-M6.

## Slide 5 - M1
Cobb-Douglas mở rộng, TFP, MAPE, forecast GDP 2030, VAR(1) ridge mở rộng; không dùng LSTM vì dữ liệu năm 2020-2025 quá ngắn.

## Slide 6 - Bài 2 và Bài 3
PuLP LP với dual values, B=100/120/140, case `x3>=30`; priority ngành và so sánh trọng số tăng trưởng/bao trùm.

## Slide 7 - Bài 4
LP phân bổ ngành-vùng: PuLP/CBC, CVXPY/SciPy cross-check và chi phí kinh tế của công bằng C5.

## Slide 8 - Bài 5
PuLP/CBC MIP chọn 15 dự án; case 100.000 tỷ và bắt buộc P1+P2.

## Slide 9 - Bài 6
TOPSIS 6 vùng theo expert weights, entropy weights, độ nhạy `w_AI=0.10-0.40`, AHP mở rộng, đối chiếu `scikit-criteria` và bản đồ Digital Index + AI Readiness dùng `vietnam.geojson`.

## Slide 10 - Bài 7
pymoo NSGA-II `ElementwiseProblem` 24 biến, scatter 3D, parallel coordinates, compromise TOPSIS và chi phí cơ hội.

## Slide 11 - Bài 8
Tối ưu động 2026-2035 bằng SLSQP và Bellman DP; phân tích cú sốc 2028 và điều chỉnh đầu tư hậu shock.

## Slide 12 - Bài 9
PuLP/CBC NetJob, đào tạo lại, ngưỡng chế biến chế tạo khi AI tối đa, Sankey và Markov chain nhóm lao động dễ tổn thương.

## Slide 13 - Bài 10 và Bài 11
Pyomo stochastic programming với CBC/GLPK, EV/VSS/EVPI/regret; Gymnasium Q-learning 10.000 episodes, DQN extension và tab RL/M6 trong Bài 12.

## Slide 14 - Bài 12
Dashboard 5 tab S1-S5, M3 phân bổ vùng-thời gian, NetJob model theo PuLP/CBC, dependency KPI, bảng test S1/S3/S5 năm 2030 và bảng rubric Cơ sở/AI-Centric/Cân bằng vùng/Xanh hóa/Khủng hoảng.

## Slide 15 - Kết luận
S5 là baseline cân bằng; dùng S3/S4 để kiểm tra đánh đổi AI, bao trùm, môi trường và rủi ro phụ thuộc. Có khai báo sử dụng AI hỗ trợ và nhóm chịu trách nhiệm kiểm chứng kết quả.
