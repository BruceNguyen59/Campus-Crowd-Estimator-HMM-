# Hướng dẫn bộ nộp cuối kỳ Project 06

Lớp **66FIT3AIN-TT02**, nhóm **G04**, project **P06**. Người đại diện: Nguyễn Đỗ Đức Anh, MSV 2401240036. Thành viên: Nguyễn Đức Minh Nhật (2401240047), Đỗ Vũ Trí Hải (2401240035). Đóng góp do nhóm cung cấp: 40% / 30% / 30%.

## 1. Bộ nộp đúng quy cách

Tên chính thức: `66FIT3AIN-TT02_G04_P06.zip`. Bên trong có một thư mục cùng tên, chứa đúng ba thư mục:

| Thư mục | Nội dung |
|---|---|
| `slides/` | Đúng PDF slides Midterm đã trình chiếu, đổi tên thành `66FIT3AIN-TT02_G04_P06_midterm_slides.pdf` |
| `code/` | Code sạch, có README và requirements; không có môi trường ảo, cache hoặc token |
| `report/` | `66FIT3AIN-TT02_G04_P06_report.docx` |

Không có slide Final. Báo cáo nộp **Word**, không nộp PDF thay thế. Hai hướng dẫn lệch nhau về số trang nên báo cáo được làm đúng 15 trang thân bài; đây là phần giao nhau của “15–20 trang” và “tối đa 15 trang”. Không tính bìa, abstract, mục lục, tài liệu tham khảo và phụ lục.

## 2. Chạy trên Windows

Mở PowerShell tại `code/`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run starter/app.py
```

Dùng Python trong `.venv` trực tiếp nên không cần đổi execution policy. Mở URL local được in ra, thường là `http://localhost:8501`. Terminal phải tiếp tục chạy. Dừng bằng Ctrl+C.

## 3. Chạy trên Fedora/Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run starter/app.py
```

Nếu chỉ có Python bản khác và đã cài uv:

```bash
uv python install 3.11
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m streamlit run starter/app.py
```

Sau khi cài thư viện, ứng dụng chạy offline.

## 4. Kiểm thử và tái lập số liệu

```bash
python -m pytest tests -q
python experiment.py --seeds 100
python scripts/verify_data.py
```

Đã qua 85 tests trên Python 3.11.18. Play/Pause đã được kiểm tra bằng trình duyệt thực: từ 1/200 lên 4/200 khi Play, rồi giữ nguyên 4/200 khi Pause. Đây là kiểm tra chức năng, không phải nghiên cứu trải nghiệm người dùng.

Thí nghiệm luôn chạy ba CSV gốc và bốn scenario bắt buộc; `--seeds 100` bổ sung 100 seed ở mỗi mức nhiễu. Số liệu accuracy và prediction tái lập được; thời gian chạy phụ thuộc máy. Muốn giữ kết quả đi kèm, thêm `--output results_rerun`.

## 5. Những điểm phải hiểu khi bảo vệ

**Forward:** lấy belief trước nhân A để dự đoán, nhân emission của quan sát mới, rồi chuẩn hóa. Kết quả là phân phối trạng thái hiện tại khi chỉ biết dữ liệu đã nhận tới bước đó.

**Viterbi:** dùng max, lưu backpointer, rồi backtrack để tìm toàn bộ đường đi có xác suất joint cao nhất. Dùng log để tránh underflow. `viterbi` trả `(path, log_joint_probability)`, không phải confidence.

**Backward và smoothing:** Backward là thông điệp, không phải posterior. Nhân Forward với Backward rồi chuẩn hóa để sửa ước lượng quá khứ bằng các quan sát về sau đã nhận.

**Noise 30%:** là hệ số pha emission với uniform, không đồng nghĩa cảm biến sai đúng 30%. Ma trận gốc vốn đã có sai số.

**Viterbi không luôn tốt hơn baseline.** Trên seed 42 ở noise weight 30%, Viterbi đạt 66.5%, baseline 69%. Trên 100 seed bổ sung, trung bình lần lượt là 71.99% và 70.33%. Hai kết quả đều được giữ lại.

**Markov assumption:** noise cao không làm quá trình ẩn trong simulator hết Markov; nó làm observation ít đáng tin. Lịch học, thời lượng đám đông và lỗi cảm biến kéo dài mới có thể làm mô hình thực tế không phù hợp.

## 6. Demo ngắn khi vấn đáp

1. Chọn `Committed benchmark`, noise 30%, kéo về đầu và tắt Evaluation mode.
2. Play rồi Pause. Giải thích nhãn sensor và phân phối LOW/MEDIUM/HIGH.
3. Bật Evaluation mode để so với truth; nói rõ truth chỉ dùng chấm, không vào core.
4. Chọn lần lượt bốn required scenario; dữ liệu được sinh đúng seed/length/noise trong đề.
5. Mở `CUSTOM-BRIEF-SPIKES`. Viterbi chỉ nhận đúng 2/5 bước HIGH dù accuracy tổng thể khoảng 87.8%.
6. Mở `CUSTOM-SUSTAINED-SENSOR-BIAS`; chỉ ra mô hình bị kéo lệch vì không có biến sensor-health.
7. Thử `data/examples/observations_only.csv`: vẫn inference được nhưng không tính accuracy vì không có truth.

## 7. Báo cáo và đóng gói

Báo cáo có bìa nhóm, sáu phần theo template, công thức Word, bảng số liệu tái lập, ảnh giao diện, sơ đồ, IEEE references và các phụ lục contribution/AI assistance. Chi tiết công việc trong contribution đang ghi chung “Shared project work”; nhóm có thể thay bằng phân công thực tế, không tự bịa vai trò.

Nếu sửa nội dung hoặc thông tin, cài `requirements-report.txt`, sửa `submission_metadata.json` và script build, rồi chạy:

```bash
python scripts/render_final_report_figures.py
python scripts/build_final_report.py
```

PDF Midterm gốc 17 trang đã được ghép nguyên vẹn. Slide 14 ghi 82% / 75,5% / 66,5%, khớp lần chạy Final. Để đóng gói lại, chạy:

```bash
python scripts/package_final_submission.py --midterm-slides /duong/dan/slides_midterm.pdf
```

`WORKING.zip` là bản làm việc nếu còn thiếu PDF gốc, không coi là bộ nộp hoàn chỉnh. Repo GitHub nhóm hiện chưa có; tạo repo rồi thêm URL thật vào README và metadata trước khi nộp. Không dùng link repo giảng viên thay cho link repo nhóm.

Chỉ một sinh viên đại diện nộp theo link/hạn giảng viên thông báo. Bộ này không tự upload hoặc nộp bài.

PDF hiện có trang đầu chỉ ghi tên project, chưa đủ học phần/lớp/nhóm/tên–MSV theo mục 4.1 của hướng dẫn. Bản gốc được giữ nguyên vì hướng dẫn cũng yêu cầu đúng file đã trình chiếu; nhóm cần làm rõ việc bổ sung thông tin bìa trước khi nộp.
