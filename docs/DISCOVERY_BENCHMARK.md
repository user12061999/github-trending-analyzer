# Đánh giá AI Discovery ngoại tuyến

Chạy `python scripts/benchmark_discovery.py` từ thư mục gốc dự án. Công cụ dùng Python chuẩn, cache tạm và dữ liệu giả lập. Mỗi lần tìm dùng chế độ Nhanh, chỉ chọn GitHub và tắt AI.

## Cách đo

[Bộ ca kiểm thử](../tests/discovery_cases.py) cố định 28 repo, 20 câu hỏi, repo mong đợi và lý do chọn cho từng câu. Mỗi nhóm có 5 câu tiếng Việt và 5 câu tiếng Anh. Trước và sau thay đổi, bộ đo đưa cùng danh sách ứng viên theo cùng thứ tự vào Discovery. Một câu đạt nếu repo mong đợi nằm trong 5 kết quả đầu.

- Với cache trống, chỉ các repo được chọn để tải mới có nội dung README. Hàm tải trả về văn bản giả lập tại chỗ.
- Với cache đầy, toàn bộ 28 README đều có trên đĩa và còn hạn.
- Hồ sơ thử nghiệm có Unity, C#, Luna Playworks, playable ads, tối ưu dung lượng và kiểm thử.

## Kết quả trước và sau V1.2

| Cache | Hồ sơ | Unity/Luna trước → sau | Chủ đề khác trước → sau | Tổng lượt thử tải cho 20 câu trước → sau |
|---|---|---:|---:|---:|
| Trống | Tắt | 7/10 → 9/10 | 8/10 → 10/10 | 48 → 60 |
| Trống | Bật | 7/10 → 9/10 | 0/10 → 10/10 | 60 → 60 |
| Đầy | Tắt | 7/10 → 10/10 | 8/10 → 10/10 | 0 → 0 |
| Đầy | Bật | 7/10 → 10/10 | 0/10 → 10/10 | 0 → 0 |

Khi cache trống, câu về báo cáo dung lượng asset trong Unity vẫn trượt. Repo `sample/observatory` chỉ có mô tả “Unity editor extension”. Bằng chứng về báo cáo nằm trong README và repo này không được chọn trong ba lượt tải. Khi cache đầy, Discovery đọc được đoạn đó trước khi loại ứng viên.

Trong lần chạy trên Windows với Python 3.12, thời gian xử lý trung vị theo nhóm khi cache trống tăng từ khoảng 1–2 ms lên 4 ms. Khi cache đầy, thời gian tăng từ khoảng 1–2 ms lên 11 ms do đọc thêm tệp. Mỗi lượt thử tải tính theo repo, kể cả khi thất bại. Trên mạng thật, một repo có thể cần nhiều yêu cầu HTTP để tìm đúng đường dẫn README.

## Giới hạn của phép đo

Kết quả chỉ phản ánh khâu chọn README và xếp hạng trên tập nhỏ cố định. Bộ đo bỏ qua quá trình lấy ứng viên từ GitHub, thời gian mạng, phí API và chất lượng câu trả lời AI. Một câu chỉ có một repo được gán nhãn trước, nên các kết quả phù hợp khác có thể chưa được tính. Khi điều chỉnh thuật toán tiếp, hãy kiểm tra thêm câu hỏi và repo chưa dùng để phát triển.

[Kiểm thử hồi quy](../tests/test_discovery_ranking.py) kiểm tra cả ba giới hạn tải 3/6/12 repo, trường hợp cache hết hạn, truy vấn AI lệch chủ đề và việc loại nguồn thiếu bằng chứng trước khi tổng hợp.
