# Kịch bản video demo 3-5 phút

## 0:00-0:30 - Mở đầu
Giới thiệu AIDEOM-VN, mục tiêu giải 12 bài toán ra quyết định và dữ liệu 2020-2025. Mở dashboard tại `http://localhost:8501`.

## 0:30-1:10 - Trang chủ và dữ liệu
Chỉ sidebar, metric GDP 2025, kinh tế số, FDI và GDP/người. Mở trang rà soát đề để cho thấy dữ liệu và `vietnam_priorities.csv`.

## 1:10-2:00 - Các mô hình cơ bản
Mở Bài 1, Bài 2 và Bài 3. Nhấn mạnh Cobb-Douglas, VAR(1) mở rộng, ghi chú không dùng LSTM vì dữ liệu thường niên quá ngắn, PuLP dual values, bảng B=100/120/140, case `x3>=30` và so sánh hai bộ trọng số tăng trưởng/bao trùm.

## 2:00-2:50 - Tối ưu cổ điển và đa mục tiêu
Mở Bài 4, Bài 5, Bài 6 và Bài 7. Trình bày so sánh PuLP/CVXPY/SciPy, chi phí công bằng vùng miền C5, MIP bằng CBC, case P1+P2, TOPSIS đối chiếu `scikit-criteria`, scatter 3D, parallel coordinates và bảng chi phí cơ hội NSGA-II.

## 2:50-3:35 - Động, lao động, bất định, RL
Mở Bài 8, Bài 9, Bài 10 và Bài 11. Chỉ so sánh SLSQP với Bellman DP, phân tích shock 2028, Sankey nhóm dễ tổn thương, ràng buộc `DisplacedJob <= 5%`, EVPI/VSS/regret, Q-learning 10.000 episodes và DQN extension.

## 3:35-4:30 - Bài 12 tích hợp
Mở Bài 12. Chỉ bản đồ Digital Index + AI Readiness dùng GeoJSON Việt Nam trong M2, chuyển qua tab RL/M6, các tab S1-S5, đọc phân bổ M3 vùng-thời gian, NetJob model theo PuLP/CBC, KPI dependency, bảng test S1/S3/S5 năm 2030 và bảng rubric Cơ sở/AI-Centric/Cân bằng vùng/Xanh hóa/Khủng hoảng.

## 4:30-5:00 - Kết thúc
Nêu cách chạy Docker: `docker compose up --build`. Chốt rằng toàn bộ mô hình đã có unit test, dashboard sẵn sàng demo và báo cáo có khai báo sử dụng AI hỗ trợ theo yêu cầu liêm chính học thuật.
