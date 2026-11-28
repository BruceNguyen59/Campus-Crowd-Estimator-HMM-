# Oral defense questions (English answers with Vietnamese explanations)

## 1. Why use an HMM?

**EN:** The true state is hidden, observations are noisy, and consecutive hidden states have temporal dependence. An HMM makes those assumptions explicit through initial, transition, and emission distributions.

**VI:** Không quan sát trực tiếp trạng thái thật; sensor sai; trạng thái liên tiếp có quan hệ. HMM mô hình hóa đúng cấu trúc đó.

## 2. What does the first-order Markov assumption mean?

**EN:** Given the current hidden state, the next hidden state is conditionally independent of earlier hidden states. This is an assumption about the hidden process, not about whether observations look smooth.

**VI:** Biết state hiện tại thì state tiếp theo không cần biết toàn bộ lịch sử state trước đó.

## 3. Does high noise invalidate that assumption?

**EN:** Not in this simulator. Noise changes the emission matrix, while the hidden trajectory still follows the same first-order transition model. Real-world violations can arise from duration, schedules, and other omitted variables.

**VI:** Nhiễu tăng ở B, không làm quá trình sinh state từ A đổi bản chất.

## 4. How does Forward differ from Viterbi?

**EN:** Forward sums over possible histories to obtain filtered marginal probabilities. Viterbi maximizes over histories and reconstructs one optimal joint path.

**VI:** Forward dùng tổng, Viterbi dùng max và backpointer. Hai câu hỏi khác nhau.

## 5. Why can a correct Viterbi implementation have lower accuracy?

**EN:** Viterbi maximizes joint path probability rather than the count of correct individual labels. Persistence may improve path probability while removing a short true event. Sampling variability also matters.

**VI:** Đường đi có xác suất cao nhất không bắt buộc trùng truth ở nhiều timestamp nhất.

## 6. Is the Viterbi score a confidence percentage?

**EN:** No. It is the joint log probability of the best path and the observations. It is not normalized over paths. The filtered posterior distribution provides current model beliefs.

**VI:** Không đổi điểm log thành “confidence”. Nếu muốn xác suất posterior của path phải chia joint cho evidence, tương đương lấy hiệu hai log rồi exp.

## 7. Why use scaling and logarithms?

**EN:** Long products of small probabilities can underflow. Forward normalizes each step and accumulates log scale factors. Viterbi adds log probabilities, with zero represented by negative infinity.

**VI:** Tránh float thành 0 chỉ vì nhân quá nhiều số nhỏ.

## 8. What do Backward outputs mean?

**EN:** They are scaled likelihood messages about later observations. They do not have to sum to one. Multiplying them by the filtered probabilities and normalizing produces smoothed posteriors.

**VI:** Backward không tự nó là posterior. Không dùng trực tiếp làm cột confidence.

## 9. Can smoothing be used online?

**EN:** At the current last timestamp, smoothing equals filtering. Earlier timestamps can be revised using later observations already received. It cannot use genuinely unreceived future data in an online system.

**VI:** Sửa quá khứ bằng dữ liệu đã nhận là được; không được lấy phần sau slider chưa nhận để giả làm realtime.

## 10. Is 30% noise the same as 30% wrong readings?

**EN:** No. It is a uniform-mixture weight applied to an already imperfect base emission matrix. The actual error depends on the hidden state distribution and the sampled observations.

**VI:** Có B gốc, rồi mới pha thêm uniform. Đếm tỷ lệ sai thực tế riêng.

## 11. How is ground-truth leakage prevented?

**EN:** Inference functions accept observation labels and model parameters only. Evaluation reads hidden_state after decoding. A test replaces every truth label and verifies that predictions and posteriors remain identical.

**VI:** Tách input của thuật toán khỏi input chấm điểm. Có test đổi truth để xác nhận prediction không đổi.

## 12. Why use the same seed across noise settings?

**EN:** The generator consumes the same number of draws in a fixed order, preserving the hidden trajectory. Changing only emissions creates a controlled paired comparison. We verify equality rather than assuming it.

**VI:** Giữ đúng yếu tố cần kiểm soát. Cùng seed chưa đủ trong mọi generator, nên phải kiểm tra lại hidden trajectory.

## 13. Why run 100 extra seeds?

**EN:** A single sequence can favor one method by chance. Additional independent sequences reveal average behavior. The unfavorable seed-42 result remains part of the report because it is required and informative.

**VI:** Không chọn seed đẹp hoặc thay kết quả gốc. Báo cáo cả một seed và trung bình nhiều seed.

## 14. Why bootstrap whole sequences?

**EN:** Timestamps within a sequence are dependent. Resampling whole independently generated sequences preserves that dependence. Paired differences also preserve the shared random seed in each comparison.

**VI:** Không coi 20.000 timestamp như 20.000 mẫu độc lập. Lấy đơn vị resample là chuỗi.

## 15. What do the confidence intervals establish?

**EN:** They quantify variability of the estimated synthetic mean under repeated sequences from this generator. They do not measure real-campus deployment accuracy or model correctness.

**VI:** Khoảng tin cậy có phạm vi cụ thể, không dùng nó làm bằng chứng hệ thống ngoài đời tốt.

## 16. Why does Forward sometimes equal the observation baseline?

**EN:** With these emissions and transitions at lower noise, the newest reading is strong enough to keep the posterior mode at that label. The probabilities still change with history even when the selected labels do not.

**VI:** Cùng nhãn dự đoán không có nghĩa thuật toán không dùng lịch sử. Nhìn distribution mới thấy khác biệt.

## 17. What are the baselines?

**EN:** The main baseline predicts the observation label. The secondary baseline always predicts the highest-prior state, LOW. Neither baseline fits to the evaluation labels.

**VI:** Không dùng “class phổ biến nhất trong truth” làm baseline được học từ chính tập test.

## 18. What does the brief-spike case show?

**EN:** Viterbi achieves about 87.8% overall accuracy but only 40% recall for HIGH, recovering two of five HIGH timestamps. Event-specific recall can matter more than overall accuracy when important events are rare.

**VI:** Class ít nhưng quan trọng có thể bị bỏ sót. Accuracy tổng không đủ.

## 19. What happens under persistent sensor bias?

**EN:** Repeated contradictory observations can pull all methods away from truth. The current HMM has no sensor-health state, so it cannot reliably distinguish a sensor fault from a real change using that model alone.

**VI:** Không hứa thuật toán chống được mọi noise. Cảm biến hỏng lâu khác nhiễu độc lập giả định trong B.

## 20. What if an observation has zero probability under every path?

**EN:** The conditional posterior is undefined because the evidence probability is zero. We raise a clear ValueError rather than returning an invented uniform posterior.

**VI:** Không tự gán phân phối đều để che lỗi. Với model mặc định các emission đều dương nên ca này chỉ xảy ra ở model tùy chỉnh.

## 21. What changed in the starter tests?

**EN:** The starter deliberately asserted that the solver raised NotImplementedError. Those three placeholder checks now verify successful inference and absence of stubs. The original data/generator checks remain, and independent oracle tests add mathematical coverage.

**VI:** Không xóa test vì fail. Đổi đúng các test vốn yêu cầu solver chưa được làm, rồi bổ sung test toán thực sự.

## 22. How do you verify mathematical correctness?

**EN:** For short two-state examples, an independent oracle enumerates all hidden paths and calculates joint probabilities directly. The DP outputs must match exact filtered and smoothed marginals, evidence, and the best path score.

**VI:** Dùng cách giải độc lập, không dùng một bản Forward khác chép cùng công thức để tự kiểm tra.

## 23. Why do the original checksum checks fail for JSON?

**EN:** Their upstream expected digests do not match the upstream JSON bytes. We preserve both originals, verify all CSV files, and include a separate verified manifest plus an audit. We do not silently rewrite the old checksum file.

**VI:** Lỗi đã tồn tại ở nguồn; có bản ghi kiểm chứng, không đổ lỗi suông.

## 24. What are the main production limitations?

**EN:** Parameters are fixed, the primary experiment assumes known noise, transitions are homogeneous, and emissions assume independent sensor errors given the state. There is no real-data calibration or sensor integration. Prefix recomputation also limits very long playback streams.

**VI:** Nêu đúng cái đã làm và chưa đo. Đề yêu cầu ứng dụng local và dữ liệu synthetic, không phải triển khai production.

## 25. What would you improve next?

**EN:** I would first collect consented real sensor data and define event costs, then test calibration, transition-duration effects, and sensor health. Incremental filtering and a bounded-lag decoder could improve responsiveness for longer streams.

**VI:** Đây là hướng phát triển được đề xuất, không phải tính năng đã triển khai.
