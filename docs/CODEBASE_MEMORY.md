# AIDEOM-VN Codebase Memory

Ghi chú này lưu mô hình tinh thần về logic và workflow hiện tại của repo AIDEOM-VN. Repo là prototype Streamlit/Docker cho đề cuối kỳ "Các mô hình ra quyết định", triển khai 12 bài toán phát triển kinh tế Việt Nam trong kỷ nguyên AI bằng dữ liệu Việt Nam 2020-2025.

## 1. Bức tranh tổng thể

- `app.py` là entrypoint Streamlit, tự thêm `src/` vào `sys.path`, nạp dữ liệu bằng `load_all()`, hiển thị sidebar và gọi các trang `bai1()` đến `bai12()`.
- `src/aideom_vn/` là lõi tính toán. Các file `m1_forecast.py` đến `m5_risk.py` là wrapper độc lập cho Bài 12, còn các module dài hơn chứa mô hình gốc cho Bài 1-11.
- `data/` chứa 4 CSV chính và `vietnam.geojson`: macro 2020-2025, 10 ngành, 6 vùng, weights/scenario priorities, boundary Việt Nam.
- `tests/test_models.py` là regression suite cấp workflow: kiểm tra loader, từng bài toán, Bài 12 tích hợp, RL và các case đặc biệt theo đề.
- Docker dùng Python 3.11 slim, cài CBC/GLPK và bật `AIDEOM_STRICT_SOLVERS=1` trong `docker-compose.yml` để solver/libraries bắt buộc lỗi thì fail rõ.

Luồng dữ liệu chính:

```text
data/*.csv + vietnam.geojson
  -> data_loader.py
  -> production/readiness/allocation/dynamic/labor/risk/rl_policy
  -> scenario.py gom M1-M6 cho S1-S5
  -> app.py hiển thị dashboard
  -> tests/test_models.py bảo vệ kết quả và shape
```

## 2. Dữ liệu và hằng số

`constants.py` là nơi gom vocabulary chung:

- `PRODUCTION_COEFFICIENTS`: Cobb-Douglas mở rộng với K=0.33, L=0.42, D=0.10, AI=0.08, H=0.07.
- `PRODUCTION_SUPPORT_SERIES`: K/L/D/AI/H 2020-2025 dùng cùng macro để suy ngược TFP.
- `SECTOR_NAME_VI`, `REGION_NAME_VI`: map nhãn tiếng Anh sang tiếng Việt.
- `ITEMS = ["I", "D", "AI", "H"]`: bốn hạng mục chính cho phân bổ vùng/thời gian và scenario.
- `BETA_MATRIX`: ma trận hiệu quả 6 vùng x 4 hạng mục cho LP vùng.
- `SCENARIO_POLICIES`: S1-S4 cố định; S5 được suy ra từ LP vùng bằng `derive_s5_shares()`.
- `PROJECTS`: 15 dự án cho MIP Bài 5.
- `LABOR_PARAMETERS`: hệ số NetJob cho 8 ngành được đưa vào mô hình lao động.
- `STOCHASTIC_SCENARIOS` và beta stochastic: dữ liệu cho Bài 10 two-stage SP.

`data_loader.py` chỉ đọc dữ liệu, gắn nhãn tiếng Việt, đọc GeoJSON và tạo bảng kiểm tra chất lượng dữ liệu. Không biến đổi mô hình nặng ở đây.

## 3. Logic Bài 1-3

`production.py`:

- `_production()` là Cobb-Douglas mở rộng.
- `estimate_tfp()` suy ngược TFP A_t từ GDP thực tế và K/L/D/AI/H.
- `fitted_output()` dùng TFP trung bình 2020-2025 để dự báo lại GDP và tính MAPE.
- `growth_decomposition()` phân rã tăng trưởng log bình quân thành TFP, K, L, D, AI, H.
- `forecast_2030()` mô phỏng theo đề 1.4.4: K tăng 6%/năm, L 0.6%/năm, D lên 30%, AI lên 100, H lên 35%, TFP tăng 1.2%/năm.
- `var_extension_forecast()` là VAR(1) ridge trên log-level, ghi rõ không dùng LSTM vì chỉ có 6 quan sát.
- `simulate_policy_path()` và `scenario_comparison()` mô phỏng S1-S5 đến 2030.

`simple_lp.py`:

- Bài 2 LP 4 biến `I, AI, H, R&D`, tối đa hóa GDP gain với tổng ngân sách, sàn từng hạng mục và ràng buộc tỷ trọng chiến lược AI+R&D.
- Có SciPy HiGHS (`solve_simple_budget`) và PuLP/CBC (`solve_simple_budget_pulp`) kèm dual/shadow price.
- Có độ nhạy B=100/120/140 và case ưu tiên nhân lực `x3 >= 30`.

`readiness.py`:

- `sector_priority()` chuẩn hóa min-max và tính Priority_i cho 10 ngành. Risk được đưa vào như penalty.
- `policy_weight_comparison()` so sánh profile tăng trưởng và bao trùm.
- `topsis()` xếp hạng 6 vùng với 8 tiêu chí; Gini là cost criterion.
- `entropy_weights()`, `compare_topsis_weights()`, `ahp_topsis()` và `scikit_criteria_topsis()` là các biến thể/đối chiếu.
- `topsis_ai_weight_sensitivity()` quét `w_AI` từ 0.10 đến 0.40 theo đề, trả cả điểm TOPSIS, rank, trọng số đã chuẩn hóa và tính ổn định top-3.

## 4. Logic Bài 4-6 và M3

`allocation.py`:

- `solve_region_allocation_pulp()` là solver chính cho LP vùng 6 x 4. Ràng buộc gồm tổng ngân sách, floor/cap mỗi vùng, sàn H, và công bằng số C5 dựa trên `digital_after = digital_before + gamma * x_D`.
- `solve_region_allocation()` là SciPy cross-check; `solve_region_allocation_cvxpy()` là CVXPY cross-check/fallback.
- `_format_region_solution()` chuẩn hóa kết quả thành allocation long table, matrix heatmap, fairness table và item totals.
- `fairness_cost_comparison()` chạy có/không có C5 để tính chi phí kinh tế của công bằng vùng.
- `derive_s5_shares()` lấy item totals từ LP PuLP, normalize thành shares K/D/AI/H cho S5. Lưu ý item `"I"` được dùng như phần K/hạ tầng trong scenario.
- `solve_project_selection()` là MIP nhị phân Bài 5, chọn 7-11 dự án dưới ngân sách tổng/năm 1-2, logic loại trừ hoặc bắt buộc P1/P2, precedence P8/P13 cần P12, chính phủ số cần P4 hoặc P5, P14 bắt buộc.
- `project_selection_cases()` chạy các case Base, Budget 100k, Require P1+P2, Risk adjusted.
- `region_time_allocation_plan()` lặp LP vùng theo năm 2026-2035 và điều chỉnh multipliers để dịch dần từ hạ tầng sang D/AI/H.

`m3_allocation.py` chỉ gom regional LP, solver compare, project MIP, cases và region-time plan thành `run_m3()`.

## 5. Logic Bài 7-10

`risk.py`:

- `gini()` dùng cho bất bình đẳng vùng và scenario risk.
- Bài 7 NSGA-II có 24 biến allocation 6 vùng x 4 hạng mục, 4 mục tiêu: maximize growth, minimize region Gini, emission, cyber risk.
- `_repair_allocation_24()` biến chromosome thô thành allocation khả thi theo budget/floor/cap/min H.
- `solve_nsga2_pareto()` dùng pymoo NSGA-II với sampling/repair khả thi, rồi xếp compromise bằng TOPSIS. Nếu thiếu pymoo và strict solver tắt, fallback sang random Pareto approximation.
- `pareto_opportunity_cost()` so nghiệm growth-max với compromise.
- Bài 10: `solve_stochastic_program_pyomo()` ưu tiên Pyomo CBC/GLPK/appsi_highs; fallback SciPy nếu strict tắt.
- Two-stage SP có first-stage budget 65.000, recourse 15.000 mỗi scenario, ràng buộc `y_AI <= 0.5*x_H`, tính objective, EVPI và VSS.
- Có deterministic scenario solutions, expected-value deterministic solution và robust regret grid search.

`dynamic.py`:

- Bài 8 mô phỏng 2026-2035 với trạng thái K/D/AI/H/A, output Y, consumption C, welfare theo `log(C)` hoặc CRRA.
- `simulate_dynamic_strategy()` chạy các chiến lược rule-based: balanced, front_load, human_first, ai_lead.
- `optimize_dynamic_slsqp()` tối ưu investment rate và shares mỗi năm bằng SLSQP, có callback trace và ràng buộc kỳ cuối `K_2035 >= K_2026`.
- `bellman_dynamic_program()` là benchmark Bellman finite-horizon trên grid K/D/AI/H/A và action set hữu hạn.
- `dynamic_path_diagnostics()` kiểm tra đầu tư không âm, budget identity, công thức TFP và điều kiện vốn kỳ cuối.
- `shock_adjustment_analysis()` so baseline và shock 2028 giảm Y 8%, trả delta của I_K/I_D/I_AI/I_H/investment_rate/Y/C.

`labor.py`:

- Bài 9 chọn 8 ngành từ sector data, tối đa hóa NetJob bằng PuLP/CBC trên `x_AI` và `x_H`.
- Ràng buộc: tổng ngân sách, optional AI/H budget theo scenario, sector cap, NetJob không âm, retraining capacity, optional displaced <= 5% lao động.
- Output gồm new jobs, upgraded jobs, displaced jobs, retraining capacity, net jobs.
- Có threshold đào tạo cho manufacturing, Sankey-ready vulnerable flows và Markov chain 3 trạng thái: lao động phổ thông, đã nâng kỹ năng, bị thay thế/chờ đào tạo.

## 6. Logic Bài 11-12

`rl_policy.py`:

- `VietnamEconomyEnv` là Gymnasium MDP với 81 state (`3^4`) và 5 action chính sách.
- State gồm tăng trưởng GDP, digital, AI capacity, unemployment risk ở mức thấp/trung bình/cao.
- Actions: truyền thống, cân bằng, số hóa nhanh, AI dẫn dắt, bao trùm; mỗi action có shares K/D/AI/H.
- Reward cân bằng tăng trưởng với penalty thất nghiệp, cyber risk và emission.
- `train_q_learning()` huấn luyện tabular Q, epsilon decay.
- Có policy extraction, evaluate fixed/Q/random policy và DQN optional qua stable-baselines3.

`scenario.py` là bộ gom Bài 12:

- `readiness_map_table()` tạo centroid 6 vùng và score Digital+AI readiness cho bản đồ.
- `scenario_labor_model_results()` chạy lại LP lao động theo shares của từng scenario, chỉ dùng phần AI+H budget.
- `scenario_risk_model_results()` tính emission/cyber/dependency/region_gini theo allocation outer product giữa trọng số GRDP vùng và item budget.
- `integrated_scenario_summary()` lấy S5 từ LP vùng, chạy `scenario_comparison()`, rồi gắn KPI labor và risk cho S1-S5.
- `rubric_policy_summary()` tạo 5 nhãn rubric riêng: Cơ sở, AI-Centric, Cân bằng vùng, Xanh hóa, Khủng hoảng.
- `rl_policy_summary()` huấn luyện Q-learning và so sánh reward với các rule actions.

Các wrapper:

- `m1_forecast.run_m1()` trả TFP, fitted, MAPE, forecast, decomposition, VAR.
- `m2_readiness.run_m2()` trả ranking ngành/vùng, entropy/AHP/sensitivity.
- `m3_allocation.run_m3()` trả LP vùng, solver compare, MIP dự án, cases, region-time.
- `m4_labor.run_m4()` trả labor LP, flows, Markov.
- `m5_risk.run_m5()` trả NSGA-II, stochastic SP, deterministic/EV/regret.

## 7. Dashboard workflow

`app.py`:

- `load_all()` cache data: macro, sectors, regions, GeoJSON.
- `cached_pareto()`, `cached_q_learning()`, `cached_bai12_rl_summary()`, `cached_dqn()` cache các tác vụ nặng.
- `home_page()` hiển thị KPI 2025, nhóm 12 bài và line chart scenario summary.
- `bai1()` đến `bai11()` lần lượt gọi các module tương ứng và hiển thị biểu đồ/bảng/case sensitivity.
- `bai12()` có tabs:
  - Tổng quan M1-M2: reuse `bai1()`, bản đồ readiness, TOPSIS.
  - Phân bổ M3: S5 shares, allocation heatmap, solver compare, region-time area chart.
  - Rủi ro M4-M5: scatter risk trade-off, labor summary.
  - RL M6: policy table và reward comparison.
  - S1-S5: từng scenario có GDP 2030, CAGR, NetJob, cyber, dependency và GDP path.
  - Test 2030: bảng S1/S3/S5, mapping rubric, bảng rubric true.
- Sidebar chỉ còn điều hướng `Trang chủ` và `Bài 1` đến `Bài 12`; trang rà soát đề `.md` đã được gỡ khỏi UI.

## 8. Tests cần nhớ

`tests/test_models.py` đang kiểm tra:

- Data shape và GeoJSON.
- Cobb-Douglas MAPE < 10, forecast/VAR tới 2030, scenario S1/S3/S5 có CAGR.
- Readiness rankings, TOPSIS sensitivity, AHP weights, scikit-criteria backend/fallback.
- LP vùng PuLP/CVXPY, fairness cost, region-time 10 năm, MIP dự án và case P1+P2.
- Labor LP, Markov chain, manufacturing threshold, stochastic SP, EV, robust regret.
- NSGA-II trả Pareto với 24 biến và opportunity cost.
- M1-M5 standalone wrappers.
- Bài 12 integrated scenario summary, map readiness, rubric labels, RL summary.
- Q-learning env API, simple LP, dynamic SLSQP/Bellman, shock adjustment, DQN availability status.

## 9. Quy tắc khi sửa repo này

- Giữ `ITEMS = ["I", "D", "AI", "H"]` nhất quán với allocation, risk, scenario và RL. Nếu đổi nghĩa `I/K`, cần sửa cả `derive_s5_shares()`, `simulate_policy_path()` và dashboard labels.
- Không thay solver chính theo đề: PuLP/CBC cho LP/MIP, Pyomo cho SP, pymoo cho NSGA-II, Gymnasium cho RL. Fallback chỉ để local smoke test khi strict solver tắt.
- Khi chỉnh mô hình, cập nhật tests tương ứng ở mức workflow thay vì chỉ test hàm đơn lẻ.
- Cẩn thận với tiếng Việt UTF-8 trong docs/dashboard; đọc/ghi bằng UTF-8.
- Bài 12 phụ thuộc gián tiếp vào nhiều module, nên bất kỳ thay đổi ở allocation/labor/risk/production đều cần kiểm tra `integrated_scenario_summary()` và `tests/test_models.py`.
