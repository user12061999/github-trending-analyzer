# Cấu hình AI: provider, model và thời điểm gọi API

Hướng dẫn này dùng chung cho CLI và dashboard local. Mặc định công cụ phân tích
bằng heuristic; khi có yêu cầu AI, nội dung được gửi tới API của provider đã chọn
và có thể phát sinh phí theo tài khoản của bạn.

## 1. Thao tác nào kích hoạt AI?

| Thao tác | Hành vi hiện tại |
|---|---|
| CLI không có cờ kích hoạt AI | Dùng heuristic, kể cả khi môi trường đã có API key |
| `--ai` | Bật AI, chọn provider theo `--provider` hoặc `AI_PROVIDER`, rồi quy tắc `auto` |
| `--provider deepseek`, `openai`, `gemini` hoặc `custom` | Tự bật AI dù không có `--ai` |
| `--api-key`, `--deepseek-key`, `--openai-key`, `--gemini-key` hoặc `--base-url` có giá trị | Tự bật AI; giới hạn truyền cấu hình vào server/lịch chạy được ghi ở mục 4 |
| Chỉ có `--provider auto`, `--model`, `--deep` hoặc các biến môi trường AI | Chưa bật AI; `--deep` chỉ mở rộng dữ liệu thu thập |
| Dashboard: bật **Dùng AI cho cả danh sách tìm kiếm** rồi tìm kiếm | Dùng lựa chọn provider/model/key trong **Tùy chọn**, hoặc cấu hình mặc định server |
| Dashboard: bấm nút phân tích AI trên một thẻ | Yêu cầu AI cho riêng repo đó, kể cả khi server khởi động không có `--ai` |
| Dashboard: gửi câu hỏi Q&A | Dùng provider trong **Tùy chọn**; **Mặc định server** theo cấu hình server, còn **Chỉ Heuristic** dùng heuristic |

Checkbox AI cho cả danh sách mặc định tắt. Khi tắt, tìm kiếm không gọi AI mới
cho cả danh sách, kể cả khi server chạy với `--ai`. Dashboard có thể khôi phục
bản phân tích AI đã lưu trong SQLite tối đa 24 giờ; thấy nhãn AI không có nghĩa
vừa phát sinh một request mới. Chế độ tìm kiếm sâu bỏ qua cache phân tích AI này.

Nút phân tích AI trên từng thẻ dùng provider/model đang chọn. **Mặc định server**
giữ cấu hình AI của server; nếu server chưa bật AI và không có key/base URL tạm,
request báo AI đang tắt. Chọn provider cụ thể để bật AI cho riêng request đó.
**Chỉ Heuristic** vô hiệu hóa nút AI từng thẻ; server cũng từ chối request AI
có lựa chọn này, kể cả khi có key hoặc server đã bật AI. Q&A dùng heuristic.

## 2. Provider, API key, model và endpoint

| `--provider` | Biến API key | Cờ key cho CLI trực tiếp | Biến model | Model mặc định trong mã | Base URL mặc định / biến ghi đè |
|---|---|---|---|---|---|
| `deepseek` | `DEEPSEEK_API_KEY` | `--deepseek-key` hoặc `--api-key` | `DEEPSEEK_MODEL` | `deepseek-chat` | `https://api.deepseek.com` / `DEEPSEEK_BASE_URL` |
| `openai` | `OPENAI_API_KEY` | `--openai-key` hoặc `--api-key` | `OPENAI_MODEL` | `gpt-4o-mini` | `https://api.openai.com/v1` / `OPENAI_BASE_URL` |
| `gemini` | `GEMINI_API_KEY` | `--gemini-key` hoặc `--api-key` | `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Endpoint Google Gemini cố định; không áp dụng base URL tùy chỉnh |
| `custom` | `AI_API_KEY` | `--api-key` | `AI_MODEL`, rồi `OPENAI_MODEL` | `gpt-4o-mini` | `https://openrouter.ai/api/v1` / `AI_BASE_URL`, rồi `OPENAI_BASE_URL` |

Các model mặc định là giá trị cấu hình trong mã; quyền truy cập và model đang
được phục vụ phụ thuộc provider. Với `custom`, đặt model đúng theo endpoint bạn
dùng. Đường gọi custom hiện yêu cầu API key có giá trị, kể cả với endpoint local;
nếu endpoint không xác thực, dùng giá trị thay thế mà endpoint đó chấp nhận.

Với CLI phân tích trực tiếp, nên chọn rõ `--provider` khi dùng `--api-key`.
`--api-key` không tự xác định provider từ nội dung key. Key truyền trực tiếp
được ưu tiên hơn key môi trường của cùng provider. Custom còn có thể dùng
`OPENAI_API_KEY` nếu không đặt `AI_API_KEY`.

Model được chọn theo thứ tự: `--model` → biến model của provider → mặc định trong
bảng. Với DeepSeek/OpenAI/custom, `--base-url` ghi đè biến base URL tương ứng;
công cụ thêm `/chat/completions` nếu URL chưa kết thúc bằng đường dẫn đó.

### Quy tắc chọn provider `auto`

`--provider` được ưu tiên hơn `AI_PROVIDER`. Khi giá trị là `auto` hoặc cả hai
đều không đặt, công cụ xét lần lượt:

1. Key truyền qua cờ riêng: `--deepseek-key` → `--gemini-key` → `--openai-key`.
2. Có `--base-url` hoặc `AI_BASE_URL`: chọn `custom`.
3. Model truyền qua `--model`: chứa `deepseek` chọn DeepSeek, chứa `gemini`
   chọn Gemini, bắt đầu bằng `gpt-`, `o1`, `o3`, `o4` chọn OpenAI.
4. Key môi trường: `DEEPSEEK_API_KEY` → `OPENAI_API_KEY` → `AI_API_KEY`.
5. Còn lại chọn Gemini, dùng `GEMINI_API_KEY` nếu có.

Các quy tắc này chỉ chọn cấu hình sau khi AI đã được bật. Đặt riêng
`AI_PROVIDER` hoặc API key môi trường chưa làm CLI gọi AI.

## 3. Ví dụ chạy

Chọn một provider và đặt key trong môi trường terminal. File `.env.example`
là mẫu tham khảo; chương trình **không tự nạp `.env`**.

Trên PowerShell:

```powershell
$env:DEEPSEEK_API_KEY = "your_deepseek_api_key"
py -3 gh_trending.py --ai --provider deepseek --deep --limit 5
```

Trên macOS/Linux:

```bash
export DEEPSEEK_API_KEY="your_deepseek_api_key"
python3 gh_trending.py --ai --provider deepseek --deep --limit 5
```

Các ví dụ dưới đây giả định đã đặt biến key tương ứng:

```bash
# Gemini
python3 gh_trending.py --ai --provider gemini --limit 5

# OpenAI
python3 gh_trending.py --ai --provider openai --model gpt-4o-mini --limit 5

# API tương thích OpenAI; cần AI_API_KEY trong môi trường
python3 gh_trending.py --ai --provider custom --base-url https://openrouter.ai/api/v1 --model qwen/qwen-2.5-72b-instruct --limit 5

# Dashboard: môi trường có key DeepSeek; chọn AI cho danh sách hoặc dùng nút từng thẻ/Q&A
python3 gh_trending.py --serve --ai --provider deepseek
```

Trên Windows, thay `python3` bằng `py -3` nếu cần. Chọn model có sẵn ở provider
của bạn; tên model trong ví dụ không bảo đảm tài khoản của bạn có quyền dùng.

## 4. Dashboard, server và lịch chạy

`--serve`, `--schedule-once` và `--daemon` nhận lựa chọn bật AI, `--provider`
và `--model`. Các cờ `--api-key`, `--deepseek-key`, `--openai-key`,
`--gemini-key` và `--base-url` hiện chỉ truyền giá trị vào pipeline CLI phân tích
trực tiếp; giá trị đó chưa được chuyển vào server hoặc lịch chạy. Các cờ này
vẫn có thể bật trạng thái AI, nên server/lịch có thể dùng key từ môi trường.

Với server và lịch chạy, đặt key/base URL qua các biến trong bảng ở mục 2.
Dashboard còn cho nhập provider, key tạm và cấu hình custom cho từng request
trong **⚙️ Tùy chọn**. Provider/model được gửi trong request ghi đè mặc định
server. Với **Mặc định server**, model của server được giữ. Nếu chọn provider
khác provider cấu hình server và không gửi model, dùng biến model/mặc định của
provider mới; model của server chỉ được kế thừa khi chọn cùng provider.
Các lựa chọn provider có sẵn trên dashboard gửi model ghi trong lựa chọn đó.
Model và base URL trong ô custom chỉ được gửi khi chọn **Custom**, tránh dùng
lại giá trị custom cũ khi chuyển provider.

Key tạm được lưu trong `sessionStorage` của tab và gửi tới server local để gọi
provider. Nút **Xóa API Key phiên** xóa key tạm; nếu môi trường server vẫn có
key, request sau có thể dùng key môi trường. Có thể chọn **Chỉ Heuristic** cho
Q&A hoặc tắt checkbox AI cho cả danh sách để dùng các đường xử lý tương ứng.

Hỏi đáp `ask` trong menu terminal `-i` hiện dùng heuristic, kể cả khi bước phân
tích danh sách đã chạy với `--ai`. Dùng Q&A trên dashboard nếu cần hỏi qua AI.

## 5. Nội dung gửi đi, lỗi và cách đọc kết quả

Request phân tích AI chứa tên/mô tả/thống kê repo, nội dung nguồn được chọn và
một mẫu phân tích từ repo đã thích trong SQLite hoặc bộ mẫu đi kèm. Chế độ
thường dùng README. Chế độ `--deep` bổ sung metadata, tối đa 3 tài liệu liên kết
trong repo; khi kết hợp AI, còn lấy cây thư mục và tối đa 2 file cấu hình/điểm
vào chương trình. Nội dung nguồn được cắt theo ngân sách ngữ cảnh của bộ phân
tích; công cụ không đọc toàn bộ code hoặc chạy repo.

Release/tag và thông tin hoạt động cộng đồng được lấy riêng để hiển thị sau
bước phân tích. Các dữ liệu đó chưa tự động được đưa vào ngữ cảnh AI hoặc trở
thành bằng chứng cho nguyên nhân tăng stars. Q&A dùng README và các trường
phân tích đã lưu làm ngữ cảnh.

Trong pipeline phân tích danh sách, thiếu key, lỗi API hoặc JSON sai schema
sẽ chuyển sang heuristic và ghi cảnh báo vào stderr của terminal. Nút phân
tích AI riêng trên thẻ báo lỗi trên dashboard khi không hoàn thành. Q&A có thể
chuyển sang heuristic nếu AI thất bại. Xem `engine_used` để biết engine/model
thực sự tạo kết quả; bản phân tích khôi phục từ cache giữ engine/model cũ.

Grounding Score kiểm tra sự hiện diện của trích dẫn và cấu trúc phân tích theo
heuristic. Bộ chấm hiện chưa xác nhận ID nguồn có tồn tại hoặc đoạn nguồn có
chứng minh nhận định hay không. Điểm cao vẫn cần được đối chiếu với nguồn và
kiểm chứng thực tế trước khi dùng để quyết định áp dụng.
