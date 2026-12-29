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
| Dashboard: bật **Dùng AI cho cả danh sách tìm kiếm** rồi tìm kiếm | Xác nhận một lần cho cả danh sách với provider/model/key trong **Tùy chọn** |
| Dashboard: bấm nút phân tích AI trên một thẻ | Yêu cầu AI cho riêng repo đó, kể cả khi server khởi động không có `--ai` |
| Dashboard: gửi câu hỏi Q&A | Mặc định dùng heuristic. Nếu chọn provider, xác nhận trước từng câu hỏi |

Tùy chọn AI cho cả danh sách mặc định tắt. Khi tắt, dashboard dùng heuristic,
kể cả khi server chạy với `--ai`. Tìm kiếm khi đó không gọi AI hoặc khôi phục thẻ AI cũ.

Khi bật AI và xác nhận tìm kiếm, dashboard có thể dùng lại bản phân tích SQLite
chưa đủ 24 giờ nếu repo, provider, model và địa chỉ dịch vụ phù hợp. Với cache cũ
thiếu thông tin địa chỉ, dashboard chỉ cho phép dùng lại trên địa chỉ mặc định
của provider tích hợp. Nhãn **AI cache** hiển thị thời điểm tạo (`ai_cached_at`).
Đọc cache không gia hạn bản phân tích và không tính lại token của lần gọi trước.

- Mỗi lượt dùng lại vẫn ghi lịch sử và cập nhật nguồn, kỳ, số sao hoặc điểm Hacker News, tốc độ tăng sao, chủ đề, điểm khớp watchlist và phản hồi của bạn.
- Release và hoạt động cộng đồng chỉ hiện khi cache riêng còn hạn. Dữ liệu tăng sao của GitHub Search dùng cache riêng tối đa 10 phút. Việc tìm danh sách repo vẫn cần kết nối mạng.
- Để yêu cầu phân tích mới, chọn **Phân tích sâu**, dùng nút AI trên một thẻ hoặc chạy server với `--serve --refresh-cache`. Các cách này bỏ qua cache phân tích AI và có thể phát sinh phí khi bạn bật AI và xác nhận.

Nút phân tích AI trên từng thẻ dùng provider/model đang chọn. Dashboard khởi động với AI tắt dù server có cờ `--ai`.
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

# Dashboard: chọn DeepSeek và Dùng khóa môi trường trong Tùy chọn nếu đã đặt DEEPSEEK_API_KEY
python3 gh_trending.py --serve
```

Trên Windows, thay `python3` bằng `py -3` nếu cần. Chọn model có sẵn ở provider
của bạn; tên model trong ví dụ không bảo đảm tài khoản của bạn có quyền dùng.

## 4. Dashboard, server và lịch chạy

Trong **⚙️ Tùy chọn**, chọn provider, nhập khóa dùng một lần hoặc bật **Dùng khóa môi trường** cho DeepSeek, OpenAI hoặc Gemini. Ba lựa chọn này luôn dùng URL chính thức. Khi thiếu khóa, thao tác AI dừng lại. Trước khi gửi, kiểm tra model, URL và nguồn khóa trong hộp xác nhận. Q&A có thể gửi cả lịch sử gần đây và nội dung repo.

Dashboard không lưu khóa vào `sessionStorage`. Khi tải lại trang hoặc chuyển sang Discovery, Trending trở về **Chỉ Heuristic**. Custom cần model, khóa nhập riêng và URL HTTPS có trong `TRENDING_ALLOWED_BASES` (các URL gốc cách nhau bằng dấu phẩy). Discovery có cấu hình riêng với `DISCOVERY_ALLOWED_BASES`. Cả hai danh sách mặc định trống.

`--schedule-once` và `--daemon` vẫn nhận lựa chọn bật AI, `--provider` và `--model`. Với lịch chạy, đặt key/base URL qua biến môi trường ở mục 2. Giá trị các cờ khóa và `--base-url` chỉ truyền vào CLI trực tiếp, nhưng các cờ này có thể bật AI cho lịch chạy.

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

Grounding Score kiểm tra cấu trúc và đối chiếu mã trích dẫn với danh sách nguồn.
Phân tích AI mới và bản cache có mã lạ sẽ bị loại. Điểm cao vẫn cần được đối
chiếu với nội dung nguồn và kiểm chứng thực tế trước khi quyết định áp dụng.

Khi tạo báo cáo Discovery có bật AI, mô hình chỉ chọn đoạn trích từ mỗi nguồn.
Dashboard đối chiếu nguyên văn với nguồn được dẫn. Phiên bản, ghi chú và ô
xác nhận thử nghiệm do người dùng quản lý riêng trong SQLite. Nếu cấu hình
`DISCOVERY_EMBED_MODEL`, bước lập chỉ mục có thể gửi văn bản ghi chú cho
dịch vụ embedding cục bộ trên `127.0.0.1:11434`.
