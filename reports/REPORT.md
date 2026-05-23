# Báo cáo tóm tắt AIDEOM-VN

## 1. Cấu trúc hệ thống

Dự án triển khai 12 bài toán và dashboard tích hợp theo đề cuối kỳ. Các module M1-M5 được tách thành file `.py` độc lập, có docstring và được kiểm thử bằng pytest.

| Module | Nội dung | File |
| --- | --- | --- |
| M1 | Cobb-Douglas, TFP, forecast 2030, VAR mở rộng | `src/aideom_vn/m1_forecast.py` |
| M2 | Priority ngành, TOPSIS vùng, entropy/AHP, scikit-criteria check | `src/aideom_vn/m2_readiness.py` |
| M3 | LP phân bổ vùng-thời gian, MIP chọn dự án | `src/aideom_vn/m3_allocation.py` |
| M4 | Lao động, NetJob, nhóm dễ tổn thương | `src/aideom_vn/m4_labor.py` |
| M5 | NSGA-II, stochastic programming, regret | `src/aideom_vn/m5_risk.py` |

## 2. Chuẩn hóa solver theo đề

- Bài 2 dùng PuLP/CBC và báo cáo dual values; SciPy HiGHS là cross-check.
- Bài 4 dùng PuLP/CBC, CVXPY và SciPy để so sánh nghiệm.
- Bài 5 dùng PuLP/CBC binary MIP, không dùng enumeration làm nghiệm chính.
- Bài 6 dùng TOPSIS numpy theo công thức và đối chiếu thêm bằng `scikit-criteria` đúng nhóm thư viện Bài 4-6.
- Bài 7 dùng pymoo NSGA-II với `ElementwiseProblem` 24 biến và 4 mục tiêu, mặc định `pop_size=100`, `n_gen=200`.
- Bài 8 dùng `scipy.optimize.minimize(method="SLSQP")` cho bài toán động 2026-2035 và có benchmark Bellman equation đệ quy.
- Bài 9 dùng PuLP/CBC cho mô hình NetJob tuyến tính.
- Bài 10 dùng Pyomo, ưu tiên CBC/GLPK theo đề; Docker bật `AIDEOM_STRICT_SOLVERS=1` để bắt lỗi nếu solver bắt buộc không chạy.
- Bài 11 bọc Q-learning trong `gymnasium.Env`, có extension DQN stable-baselines3.

## 3. Phân tích bổ sung đã khớp đề

- Bài 3 có hai bộ trọng số “tăng trưởng” và “bao trùm”.
- Bài 2 có bảng độ nhạy đúng 3 mốc B = 100, 120, 140 và case ưu tiên nhân lực số `x3 >= 30`.
- Bài 4 có bảng so sánh mô hình có/không có ràng buộc công bằng C5 để tính chi phí kinh tế của công bằng vùng miền.
- Bài 5 có case ngân sách 100.000 tỷ và case bắt buộc chọn cả P1 + P2.
- Bài 7 có scatter 3D, parallel coordinates, nghiệm compromise TOPSIS và bảng chi phí cơ hội giữa nghiệm tăng trưởng cao nhất với nghiệm thỏa hiệp.
- Bài 8 có Bellman DP benchmark, phân tích cú sốc 2028 và bảng/đồ thị điều chỉnh `I_K`, `I_D`, `I_AI`, `I_H` sau cú sốc.
- Bài 9 có Sankey/swimming lane cho nhóm dễ tổn thương, ràng buộc `DisplacedJob <= 5%` và ngưỡng đào tạo cho ngành chế biến chế tạo khi đầu tư AI tối đa.
- Bài 10 có deterministic từng kịch bản, EV, SP, VSS, EVPI và robust regret.
- Bài 11 chạy Q-learning mặc định 10.000 episodes, so sánh `pi*`, rule `a1`, rule `a3`, random và DQN.
- Bài 12 có M3 phân bổ ngành-vùng-thời gian, bản đồ Digital Index + AI Readiness, tab RL/M6, KPI dependency trong M5, 5 tab S1-S5, bảng test S1/S3/S5 năm 2030 và bảng 5 kịch bản rubric Cơ sở/AI-Centric/Cân bằng vùng/Xanh hóa/Khủng hoảng.
- M1 có mở rộng VAR(1) ridge trên log-level 2020-2025; LSTM được ghi rõ là không dùng vì chuỗi thường niên chỉ có 6 quan sát, không đủ tin cậy để huấn luyện mạng sâu.
- Bài 6 có bảng so sánh backend `scikit-criteria`; Docker strict sẽ báo lỗi nếu thư viện bắt buộc không chạy.

## 4. Tài liệu nộp

- Báo cáo 25 trang: `reports/AIDEOM_VN_25_PAGE_REPORT.md`.
- Slide 15 trang: `reports/AIDEOM_VN_15_SLIDES.md`.
- Kịch bản video demo 3-5 phút: `reports/VIDEO_DEMO_SCRIPT_3_5_MIN.md`.

## 5. Khai báo sử dụng AI

Dự án có sử dụng AI hỗ trợ rà soát yêu cầu đề bài, gợi ý cấu trúc mã nguồn, viết kiểm thử và biên tập tài liệu. Nhóm thực hiện chịu trách nhiệm kiểm chứng dữ liệu, chạy lại mô hình, đọc kết quả, sửa lỗi và bảo đảm nội dung nộp là sản phẩm đã được thẩm định, không sao chép nguồn ngoài khi chưa trích dẫn.

## 6. Nguồn dữ liệu và hình-bảng chính

Nguồn dữ liệu chính: Tổng cục Thống kê/NSO-GSO, Bộ KH&CN, Bộ TT&TT/MIC, Bộ KH&ĐT/MPI, World Bank, WIPO Global Innovation Index, Stanford AI Index và `data/vietnam.geojson`. Các bảng chính gồm KPI macro 2020-2025, Priority 10 ngành, TOPSIS 6 vùng, test S1/S3/S5 năm 2030. Các hình chính gồm TFP, phân rã tăng trưởng, heatmap phân bổ M3, Pareto NSGA-II, Sankey lao động, bản đồ Digital Index + AI Readiness.
