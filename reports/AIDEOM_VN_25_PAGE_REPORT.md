# AIDEOM-VN - Báo cáo 25 trang

Ghi chú xuất bản: mỗi mục "Trang N" tương ứng một trang nội dung khi export PDF. Các dấu `<!-- pagebreak -->` dùng để ngắt trang. Báo cáo theo cấu trúc IMRaD: Introduction, Methods, Results and Discussion.

## Trang 1 - Bìa

**AIDEOM-VN: AI-Driven Decision Optimization Model for Vietnam** là nguyên mẫu hỗ trợ ra quyết định phát triển kinh tế Việt Nam trong kỷ nguyên AI. Hệ thống tích hợp 12 bài toán mô hình hóa từ Cobb-Douglas, LP/MIP, TOPSIS, NSGA-II, tối ưu động, stochastic programming đến Q-learning. Dữ liệu sử dụng giai đoạn 2020-2025 và ba lớp dữ liệu 2024 gồm macro, ngành và vùng.

Sản phẩm bàn giao gồm dashboard Streamlit chạy bằng Docker, mã nguồn Python mô-đun hóa, unit tests, báo cáo 25 trang, slide 15 trang và kịch bản video demo 3-5 phút. Mục tiêu không chỉ là có nghiệm tối ưu, mà là tạo một quy trình có thể giải thích được cho hoạch định chính sách.

<!-- pagebreak -->

## Trang 2 - Executive Summary

Báo cáo này trình bày một pipeline định lượng cho AIDEOM-VN. M1 dự báo kinh tế bằng Cobb-Douglas mở rộng và VAR(1) ridge; M2 đánh giá sẵn sàng số theo ngành/vùng; M3 tối ưu phân bổ ngân sách; M4 mô phỏng lao động; M5 đánh giá rủi ro và bất định; M6 dashboard và RL hỗ trợ ra quyết định. Dashboard có 5 tab S1-S5 theo bảng kịch bản chính của đề và một bảng rubric riêng gồm Cơ sở, AI-Centric, Cân bằng vùng, Xanh hóa, Khủng hoảng.

Kết quả trọng tâm là bảng KPI năm 2030 cho S1/S3/S5, bản đồ Digital Index + AI Readiness, phân bổ vùng-thời gian M3, NetJob và các chỉ số emission/cyber/dependency. Khuyến nghị chính sách là dùng S5 như baseline cân bằng, kiểm tra áp lực AI bằng S3, kiểm tra bao trùm bằng S4 và dùng kịch bản Khủng hoảng trong rubric để stress-test khả năng chống chịu.

<!-- pagebreak -->

## Trang 3 - Introduction

Việt Nam đang bước vào giai đoạn tăng trưởng mới, trong đó vốn vật chất, chuyển đổi số, năng lực AI và nhân lực số cùng quyết định năng suất dài hạn. Các quyết định chính sách có bản chất đa mục tiêu: tăng GDP, giảm chênh lệch vùng, bảo vệ việc làm, kiểm soát rủi ro mạng, giảm phát thải và tránh phụ thuộc công nghệ. Vì vậy, một mô hình đơn lẻ không đủ để mô tả toàn bộ bài toán.

AIDEOM-VN được xây dựng như một hệ thống liên kết nhiều mô hình. Các bài 1-11 cung cấp từng khối kỹ thuật, còn Bài 12 tích hợp các khối đó vào dashboard ra quyết định. Cách tổ chức này giúp người dùng nhìn được đánh đổi giữa các mục tiêu thay vì chỉ tối đa hóa một hàm mục tiêu duy nhất.

<!-- pagebreak -->

## Trang 4 - Dữ liệu và nguồn

Dữ liệu chính gồm `vietnam_macro_2020_2025.csv`, `vietnam_sectors_2024.csv`, `vietnam_regions_2024.csv` và file tự sinh `vietnam_priorities.csv`. Dữ liệu macro có GDP, tăng trưởng, GDP/người, kinh tế số, FDI, năng suất, chi KH&CN và các biến hỗ trợ K, L, D, AI, H. Dữ liệu ngành có tăng trưởng, lao động, xuất khẩu, AI readiness, rủi ro tự động hóa và R&D. Dữ liệu vùng có GRDP, FDI, digital index, AI readiness, lao động có đào tạo, Gini và internet.

Nguồn tham chiếu: Tổng cục Thống kê/NSO-GSO, Bộ KH&CN, Bộ TT&TT/MIC, Bộ KH&ĐT/MPI, World Bank, WIPO Global Innovation Index, Stanford AI Index, các quyết định 749/QĐ-TTg, 127/QĐ-TTg, 411/QĐ-TTg và Nghị quyết 57-NQ/TW. Các biến đều giữ đơn vị, năm cơ sở và ghi chú nguồn ở dashboard.

<!-- pagebreak -->

## Trang 5 - Kiến trúc hệ thống

Ứng dụng dùng Streamlit cho dashboard, Plotly cho trực quan hóa, Docker cho triển khai, pytest cho kiểm thử. Thư mục `src/aideom_vn` chứa các module tính toán; `app.py` chỉ đóng vai trò điều phối UI. Thiết kế này giúp kiểm thử mô hình độc lập với giao diện và giảm nguy cơ lỗi khi dashboard thay đổi.

Các module độc lập gồm `m1_forecast.py`, `m2_readiness.py`, `m3_allocation.py`, `m4_labor.py`, `m5_risk.py`; M6 nằm trong dashboard và `scenario.py`. M1-M5 có docstring và unit test. M6 nối đầu ra M1-M5 với Q-learning để hỗ trợ lựa chọn hành động chính sách thích nghi.

<!-- pagebreak -->

## Trang 6 - Methods: M1 Cobb-Douglas

M1 dùng hàm sản xuất Cobb-Douglas mở rộng: GDP phụ thuộc vào vốn K, lao động L, kinh tế số D, năng lực AI và nhân lực số H. TFP được tính ngược từ dữ liệu 2020-2025. Sau đó lấy trung bình TFP để tính fitted GDP và MAPE. Phân rã tăng trưởng dùng dạng log để chia đóng góp thành K, L, D, AI, H và TFP.

**Hình 1. TFP và GDP fitted/forecast.** Dashboard hiển thị TFP theo năm, fitted GDP và dự báo 2030. M1 cũng thêm VAR(1) ridge trên log-level cho GDP, K, L, D, AI, H, TFP. LSTM không dùng vì chuỗi thường niên chỉ có 6 quan sát, không đủ tin cậy để huấn luyện mạng sâu.

<!-- pagebreak -->

## Trang 7 - Results: Bài 1 và Bài 2

Bài 1 cung cấp MAPE, A trung bình và GDP 2030 dự báo. Biểu đồ phân rã cho phép xác định yếu tố mới nào đóng góp nhiều nhất vào tăng trưởng. Bài 2 giải LP ngân sách 4 hạng mục bằng PuLP/CBC, có dual values và SciPy HiGHS cross-check. Bảng độ nhạy đúng ba mốc B = 100, 120, 140 và case `x3 >= 30` trả lời trực tiếp câu 2.4.3-2.4.4.

**Bảng 1. Kết quả LP ngân sách số.** Bảng trong dashboard gồm phân bổ I/D/H/R&D, objective, ngân sách dùng, shadow price ngân sách và thay đổi Z* khi tăng ngân sách hoặc nâng sàn nhân lực số.

<!-- pagebreak -->

## Trang 8 - Methods: M2 Priority ngành

Bài 3 xây dựng chỉ số Priority cho 10 ngành bằng chuẩn hóa min-max. Các tiêu chí gồm tăng trưởng, năng suất, lan tỏa, xuất khẩu, việc làm, AI readiness và rủi ro tự động hóa. Rủi ro được đảo dấu để ngành có rủi ro thấp được ưu tiên hơn. Bộ trọng số mặc định được lấy từ đề, sau đó chạy sensitivity với trọng số AI từ 0,05 đến 0,40.

Mô hình bổ sung hai bộ trọng số chính sách: định hướng tăng trưởng ưu tiên năng suất/xuất khẩu, định hướng bao trùm ưu tiên việc làm/lan tỏa/giảm rủi ro. So sánh hai bộ trọng số cho thấy ưu tiên ngành thay đổi thế nào khi mục tiêu chính sách đổi từ tăng trưởng sang bao trùm.

<!-- pagebreak -->

## Trang 9 - Results: Bài 3 và Bài 6

Bài 6 dùng TOPSIS cho 6 vùng theo expert weights, entropy weights và AHP mở rộng. Code có hai implementation: numpy tự cài theo công thức và `scikit-criteria` để đối chiếu đúng nhóm thư viện trong đề. Độ nhạy `w_AI=0.10-0.40` kiểm tra độ ổn định Top-3.

**Hình 2. Bản đồ Digital Index + AI Readiness.** Bài 12 dùng `data/vietnam.geojson` làm lớp biên giới Việt Nam thật, sau đó đặt điểm dữ liệu 6 vùng kinh tế-xã hội lên bản đồ theo Digital Index và AI Readiness. **Bảng 2. TOPSIS 6 vùng** gồm điểm C*, rank expert, rank entropy và backend `scikit-criteria`.

<!-- pagebreak -->

## Trang 10 - Methods: M3 phân bổ vùng và dự án

Bài 4 là LP 6 vùng x 4 hạng mục bằng PuLP/CBC, có CVXPY và SciPy để so sánh nghiệm. Mô hình có ràng buộc công bằng C5, sàn/vùng, trần/vùng và ngân sách tổng. Bài 5 là MIP chọn 15 dự án bằng PuLP/CBC, với binary variables, precedence, mutual exclusion, ngân sách tổng, ngân sách năm 1-2 và ràng buộc an ninh mạng.

Trong Bài 12, M3 mở rộng thành phân bổ vùng-thời gian 2026-2035. Tỷ trọng được điều chỉnh theo tiến độ chính sách để dịch chuyển từ hạ tầng vật chất sang D, AI và H khi nền tảng hấp thụ tốt hơn.

<!-- pagebreak -->

## Trang 11 - Results: Bài 4

Dashboard hiển thị heatmap phân bổ tối ưu 6x4, bảng fairness và so sánh solver. Câu 4.4.4 được xử lý bằng bảng "with fairness vs without fairness", trong đó chênh lệch GDP gain là chi phí kinh tế của công bằng vùng miền. Nếu chi phí thấp, ràng buộc công bằng nên được giữ vì tăng bao trùm mà không làm giảm nhiều hiệu quả.

**Hình 3. Heatmap M3 allocation.** Heatmap cho biết vùng nào nhận ngân sách lớn nhất và hạng mục nào được ưu tiên tại từng vùng. Đây là hình trung tâm cho phần phân bổ chính sách.

<!-- pagebreak -->

## Trang 12 - Results: Bài 5

Bài 5 chạy case cơ sở, nới ngân sách lên 100.000 tỷ, bắt buộc chọn P1+P2 và tối đa hóa NPV kỳ vọng có xác suất hoàn thành. Kết quả báo danh mục dự án, tổng chi phí, tổng lợi ích, số dự án được chọn và NPV/cost. Case P1+P2 kiểm tra khả thi khi Quốc hội yêu cầu redundancy trung tâm dữ liệu.

Mô hình MIP tốt hơn enumeration vì dùng solver CBC, biểu diễn rõ ràng binary decision và constraints. Enumeration chỉ phù hợp minh họa nhỏ, còn yêu cầu đề bài là PuLP/CBC.

<!-- pagebreak -->

## Trang 13 - Methods: Bài 7 NSGA-II

Bài 7 được triển khai bằng pymoo NSGA-II với `ElementwiseProblem`, 24 biến quyết định và 4 mục tiêu: tăng trưởng, bất bình đẳng vùng, phát thải, rủi ro mạng. Ràng buộc ngân sách và min/max allocation được đưa vào hàm phạt. Dashboard có scatter 3D, parallel coordinates, compromise score và bảng chi phí cơ hội.

**Hình 4. Pareto NSGA-II.** Scatter 3D thể hiện trade-off giữa growth gain, region gini, emission và cyber risk. Nghiệm compromise TOPSIS giúp chọn phương án không cực đoan.

<!-- pagebreak -->

## Trang 14 - Results: Bài 7

Bảng chi phí cơ hội so sánh nghiệm tăng trưởng cao nhất với nghiệm thỏa hiệp. Nếu nghiệm tăng trưởng cao làm tăng mạnh emission hoặc cyber risk, chính sách nên chọn compromise. Docker bật strict solver để buộc pymoo NSGA-II chạy thật trong môi trường nộp.

Kết quả Pareto cũng được đưa vào M5 để tạo các KPI rủi ro trong Bài 12. Điều này giúp dashboard không chỉ báo GDP mà còn báo chi phí môi trường/an ninh/phụ thuộc của từng kịch bản.

<!-- pagebreak -->

## Trang 15 - Methods: Bài 8 tối ưu động

Bài 8 mô phỏng trạng thái K, D, AI, H, Y, C trong giai đoạn 2026-2035. Code có chiến lược trải đều, front-load, AI-led, inclusive, nghiệm SLSQP và benchmark Bellman equation đệ quy trên lưới trạng thái hữu hạn. SLSQP tối ưu continuous shares; Bellman DP kiểm tra logic động rời rạc và hành động chính sách theo thời gian.

Cú sốc năm 2028 giảm Y 8% được mô phỏng để xem mô hình điều chỉnh đầu tư hậu shock. Dashboard hiển thị delta của `I_K`, `I_D`, `I_AI`, `I_H` và `investment_rate`.

<!-- pagebreak -->

## Trang 16 - Results: Bài 8

Kết quả so sánh welfare cho thấy các chiến lược front-load hoặc cân bằng số có thể tạo GDP 2035 cao hơn nhưng chịu trade-off tiêu dùng hiện tại. Bellman DP cung cấp một benchmark dễ giải thích: tại mỗi năm và trạng thái rời rạc, mô hình chọn hành động tối đa hóa giá trị hiện tại cộng giá trị tương lai.

Phân tích shock 2028 cho thấy hệ thống cần tăng vai trò H và D sau cú sốc để phục hồi năng lực hấp thụ, thay vì chỉ bơm thêm K. Đây là insight quan trọng cho chính sách chống chịu.

<!-- pagebreak -->

## Trang 17 - Methods: Bài 9 lao động

Bài 9 tối đa hóa NetJob bằng PuLP/CBC theo đầu tư AI và đào tạo lại. Công thức NetJob gồm việc mới, nâng cấp kỹ năng, việc bị thay thế và năng lực đào tạo lại. Ràng buộc `DisplacedJob <= 5%` được đưa vào UI và mô hình LP. Câu 9.4.2 tính ngưỡng đào tạo tối thiểu cho chế biến chế tạo khi đầu tư AI đạt trần.

M4 bổ sung Markov chain cho nhóm lao động dễ tổn thương: nông nghiệp, xây dựng, bán buôn-bán lẻ. Các trạng thái gồm lao động phổ thông, đã nâng kỹ năng và bị thay thế/chờ đào tạo.

<!-- pagebreak -->

## Trang 18 - Results: Bài 9

**Hình 5. Sankey lao động dễ tổn thương.** Sankey mô tả luồng việc mới, nâng cấp kỹ năng và nguy cơ bị thay thế. Biểu đồ area Markov chain cho thấy quy mô lao động ở từng trạng thái qua 2026-2035. Khi ràng buộc DisplacedJob <= 5% được bật, mô hình buộc ngân sách H tăng để giữ NetJob không âm.

Bảng lao động trong dashboard báo `new_jobs`, `upgraded_jobs`, `displaced_jobs`, `retraining_capacity` và `net_jobs`. Kết quả này được đưa vào Bài 12 dưới dạng `net_jobs_model`, tính lại bằng PuLP/CBC theo từng tỷ trọng chính sách.

<!-- pagebreak -->

## Trang 19 - Methods: Bài 10 stochastic programming

Bài 10 dùng Pyomo cho quy hoạch ngẫu nhiên hai giai đoạn. First-stage là quyết định here-and-now theo I, D, AI, H. Second-stage là recourse theo từng kịch bản. Ràng buộc quan trọng là mở rộng AI trong giai đoạn hai phụ thuộc đầu tư H ở giai đoạn một, phản ánh giới hạn nhân lực.

Code ưu tiên CBC/GLPK/appsi_highs trong Pyomo. Docker đặt `AIDEOM_STRICT_SOLVERS=1`, nên nếu CBC/GLPK/Pyomo hoặc pymoo/scikit-criteria không chạy được thì hệ thống báo lỗi ngay.

<!-- pagebreak -->

## Trang 20 - Results: Bài 10

**Bảng 3. Stochastic SP và regret.** Dashboard có deterministic solution từng kịch bản, expected-value solution, stochastic solution, VSS, EVPI và robust regret. VSS đo giá trị của việc xét bất định trước khi quyết định; EVPI đo giá trị thông tin hoàn hảo; regret đo thiệt hại trong kịch bản xấu nhất.

Khi VSS dương, chính sách xác suất tốt hơn lấy trung bình kịch bản đơn giản. Khi EVPI cao, hệ thống nên đầu tư thêm vào dữ liệu dự báo và cảnh báo sớm. Đây là diễn giải chính sách cốt lõi của Bài 10.

<!-- pagebreak -->

## Trang 21 - Methods: Bài 11 RL

Bài 11 mô hình hóa nền kinh tế như `gymnasium.Env` với 81 trạng thái và 5 hành động. Trạng thái gồm tăng trưởng GDP, digital, AI capacity và unemployment risk. Hành động gồm truyền thống, cân bằng, số hóa nhanh, AI dẫn dắt, bao trùm. Q-learning dùng learning rate 0,1, discount 0,95 và epsilon giảm dần về 0,05 qua 10.000 episodes.

Mở rộng DQN dùng stable-baselines3 với 2 hidden layers x 64 units. DQN là tùy chọn vì có thể nặng; dashboard đặt sau checkbox để demo nhanh mà không làm chậm luồng chính.

<!-- pagebreak -->

## Trang 22 - Results: Bài 11 và M6

Tab Bài 11 báo learning curve, bảng chính sách `π*` theo 5 trạng thái đại diện và reward của `π*` so với a1, a3, random. Trong Bài 12, M6 đưa RL vào pipeline bằng bảng action khuyến nghị và bảng reward so sánh toàn bộ 5 rule-based actions.

Điểm quan trọng về chính sách: RL không thay thế quyết định chính trị-xã hội. Nó chỉ là mô hình đề xuất hành động trong trạng thái mô phỏng. Người ra quyết định vẫn cần kiểm tra tính khả thi, công bằng, ràng buộc ngân sách và ưu tiên thể chế.

<!-- pagebreak -->

## Trang 23 - Bài 12 dashboard tích hợp

Dashboard Bài 12 có các phần M1-M6 và 5 tab riêng S1-S5. Tổng quan có forecast M1, VAR note, bản đồ readiness M2 và TOPSIS. Phân bổ có M3 heatmap và vùng-thời gian 2026-2035. Rủi ro có NetJob, emission, cyber, dependency. RL có policy summary. Test 2030 có bảng S1/S3/S5 và bảng rubric.

**Bảng 4. KPI 2030.** Bảng chính gồm GDP 2030, CAGR, NetJob model, emission index, cyber risk và dependency index cho S1/S3/S5. Bảng này đáp ứng yêu cầu test tối thiểu 3 kịch bản.

<!-- pagebreak -->

## Trang 24 - Discussion và khuyến nghị

S1 truyền thống giúp ổn định nhưng có nguy cơ bỏ lỡ hiệu ứng số hóa và AI. S3 AI dẫn dắt có thể tăng năng lực công nghệ nhanh nhưng dễ tăng cyber risk và dependency nếu H không đủ. S4 bao trùm làm giảm rủi ro lao động và vùng yếu nhưng có thể hy sinh một phần tăng trưởng ngắn hạn. S5 tối ưu cân bằng là baseline khuyến nghị vì kết hợp phân bổ từ mô hình với kiểm tra rủi ro.

Bảng rubric Cơ sở, AI-Centric, Cân bằng vùng, Xanh hóa, Khủng hoảng giúp chấm theo F2.2. Kịch bản Khủng hoảng giảm hiệu quả GDP và tăng emission/cyber/dependency để stress-test khả năng chống chịu.

<!-- pagebreak -->

## Trang 25 - Kiểm thử, nguồn tham khảo và liêm chính học thuật

Unit test kiểm tra data loader, M1-M5 độc lập, PuLP/CVXPY/Pyomo/pymoo/gymnasium, M1 VAR, scikit-criteria TOPSIS, bản đồ readiness, rubric scenarios, RL summary và dashboard import. Docker chạy bằng `docker compose up --build`.

Tài liệu tham khảo chính: Nghị quyết 57-NQ/TW; Quyết định 749/QĐ-TTg; Quyết định 127/QĐ-TTg; Quyết định 411/QĐ-TTg; GSO/NSO; MoST; MIC; MPI; World Bank; WIPO Global Innovation Index; Stanford AI Index; PuLP, CVXPY, Pyomo, pymoo, Gymnasium, Stable-Baselines3. Khai báo sử dụng AI: AI được dùng để hỗ trợ rà soát đề, gợi ý cấu trúc code, viết kiểm thử và biên tập. Nhóm thực hiện chịu trách nhiệm kiểm chứng, chạy lại mô hình và thẩm định toàn bộ kết quả trước khi nộp.
