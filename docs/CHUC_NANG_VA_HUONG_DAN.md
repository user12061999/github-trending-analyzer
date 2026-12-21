# GitHub Trending Analyzer — Chức năng và hướng dẫn

Bản đóng gói ngày 01/10/2026. Tài liệu mô tả hành vi của mã nguồn đi kèm.

## 1. Mục đích

Tìm repository công khai trên GitHub, theo dõi stars mới và đọc tài liệu để
hiểu project làm gì, hoạt động thế nào, phù hợp với ai và còn giới hạn gì.
Công cụ có dashboard local, CLI và xuất báo cáo. Không cần package Python bên ngoài.

## 2. Cài đặt và chạy

Yêu cầu: Python 3.8 trở lên, kết nối Internet và chứng chỉ TLS hợp lệ cho Python.
Không cần Node.js, cơ sở dữ liệu hoặc API key ở chế độ mặc định.

Giải nén ZIP, mở terminal trong thư mục `github-trending-analyzer`, chạy:

```bash
python3 gh_trending.py --serve
```

Trên Windows có thể dùng `py -3 gh_trending.py --serve`.
Trên macOS/Linux cũng có thể dùng launcher:

```bash
chmod +x trending
./trending --serve
```

Mở `http://127.0.0.1:8766/`. Nhấn Ctrl+C ở terminal để dừng.
Nếu port đang được dùng:

```bash
python3 gh_trending.py --serve --port 8767 --no-browser
```

Server chỉ chạy trên máy local. File HTML xuất riêng không thay thế server tìm kiếm.

## 3. Tìm project trên dashboard

| Điều khiển | Chức năng |
|---|---|
| Từ khóa | Nhập một từ hoặc nhiều từ khóa ngăn cách bằng dấu phẩy |
| Tìm kiếm theo tên project | GitHub Search với `in:name` |
| Tìm theo nội dung project | GitHub Search với `in:readme`; tìm nội dung README được lập chỉ mục |
| Số lượng project | Từ 1 đến 30; có thể nhận ít hơn nếu GitHub không đủ kết quả |
| Cách khớp | Khớp tất cả hoặc ít nhất một từ khóa |
| Ngôn ngữ | Giới hạn ngôn ngữ lập trình của repository |
| Sắp xếp khi có từ khóa | Phù hợp nhất, tổng stars giảm dần hoặc cập nhật gần nhất |
| Kỳ Trending | Hôm nay, tuần này hoặc tháng này; dùng khi từ khóa trống |
| Phân tích sâu | Tải README mới, metadata và tài liệu liên kết trước khi phân tích |
| Tìm kiếm / Enter | Gọi GitHub và phân tích danh sách project mới |

Ví dụ: chọn **Tên project**, nhập `ml-agents`, số lượng `1` để tìm theo tên.
Chọn **Nội dung README**, nhập `voice cloning` để tìm chức năng dù tên repo
không có cụm từ đó. Chế độ nội dung chưa tìm toàn bộ source code hoặc mọi file.
Kết quả loại bỏ fork và repository archived, chỉ lấy repository công khai.

### Khi để trống từ khóa

Lấy toàn bộ danh sách GitHub Trending của kỳ/ngôn ngữ đã chọn, xếp theo số
stars mới giảm dần rồi mới lấy số lượng yêu cầu. Khi bằng số stars mới,
ưu tiên tổng stars lớn hơn rồi theo tên. Đây là xếp hạng trong danh sách
Trending GitHub cung cấp, không phải toàn bộ repository trên GitHub.

Các lựa chọn cách khớp và sắp xếp tìm kiếm bị vô hiệu hóa khi từ khóa trống.
Kỳ Trending bị vô hiệu hóa khi có từ khóa. Dữ liệu GitHub có thể thay đổi
giữa các lần tìm; thứ tự ổn định nếu dữ liệu nguồn không đổi.

### Bộ đếm và lọc sau khi tải

Dashboard ghi số đang hiển thị, số đã tải và tổng kết quả GitHub báo về.
Với Trending, tổng là số project trong trang Trending đã lấy. Tổng GitHub
Search không có nghĩa công cụ đã tải tất cả các kết quả đó.

Bộ lọc phân loại, độ hoàn thiện, bứt phá (Trending), khớp sở thích và thay thế
thương mại chỉ lọc danh sách đã tải. **Xóa bộ lọc** reset form và các bộ lọc,
không gọi GitHub và không tự tải danh sách khác. Nếu tìm kiếm lỗi, giữ lại
kết quả trước đó và hiển thị thông báo.

## 4. Tăng trưởng project

| Loại kết quả | Dữ liệu hiển thị |
|---|---|
| Trending | Stars mới trong kỳ ngày/tuần/tháng từ trang GitHub Trending; nhãn velocity theo heuristic |
| Tìm theo tên hoặc README | Tổng stars riêng; stars mới hôm nay, 7 ngày và 30 ngày từ GitHub Star History API |

Cửa sổ 7/30 ngày bao gồm ngày hiện tại, chưa kết thúc. Lịch sử được gom từ
bucket ngày của GitHub; ranh giới ngày có thể lệch UTC. Đây là số lượt thêm
star, không trừ lượt bỏ star và không phải phần trăm tăng trưởng ròng.

Tăng trưởng tìm kiếm được cache trong bộ nhớ server tối đa 10 phút. Khởi động
lại server xóa cache này. Nếu API lỗi, giới hạn truy cập hoặc thiếu ngày trong
một cửa sổ, cửa sổ đó ghi **Chưa có dữ liệu**. Số **+0** chỉ dùng khi có dữ liệu
đủ xác nhận không có stars mới trong cửa sổ tương ứng. Kết quả Search không
được tự gắn nhãn GitHub Trending hoặc Breakout.

Nguồn: [GitHub Star History API](https://docs.github.com/en/rest/activity/starring#get-repository-star-history).

## 5. Nội dung phân tích trên thẻ project

- Tên, link GitHub, ngôn ngữ, tổng stars và tăng trưởng.
- Tác dụng cốt lõi, mô tả, phân loại và tính năng trích từ tài liệu.
- Tech stack và lệnh chạy thử nếu tìm thấy. Nút **Copy** chỉ sao chép lệnh,
  công cụ không tự chạy hoặc cài project được tìm thấy.
- Chuyên ngành/vị trí phù hợp và bài toán thực tế theo bộ phân tích.
- Điểm phù hợp với watchlist, nhãn độ hoàn thiện, nhận diện thay thế thương mại.
- Mục mở rộng **Phân tích sâu**: cơ chế/kiến trúc, ví dụ, giới hạn, điều kiện
  áp dụng, so sánh, bằng chứng, nguồn và thông tin còn thiếu.
- Release mới nhất hoặc tag, cùng thông tin hoạt động cộng đồng nếu tải được.

Các nhãn độ hoàn thiện, velocity, phân loại, phù hợp và thay thế là kết quả
heuristic từ mô tả/tài liệu/stars, không phải kiểm chứng production hoặc
đánh giá bảo mật. Công cụ chưa chạy repo, xác minh benchmark hoặc đọc toàn bộ
code. Số stars và release chưa đủ để kết luận nguyên nhân đang thịnh hành.
Features heuristic chỉ lấy từ README và có nguồn; use case được đánh dấu là
gợi ý thử nghiệm. Tác động thực tế ghi “chưa đủ bằng chứng” nếu nguồn không
xác nhận.

### Đọc nhãn đánh giá và điểm Grounding

| Nhãn/điểm | Ý nghĩa và giới hạn |
|---|---|
| Maturity `production` | Nhiều tín hiệu triển khai trong README, chưa xác minh CI, license áp dụng, độ ổn định hoặc bảo mật |
| Maturity `beta` | Có tín hiệu phát triển trong README, chưa xác minh phần mềm chạy được |
| Maturity `experimental` / `unknown` | Tài liệu có dấu hiệu thử nghiệm / chưa đủ dữ liệu; course/list/dataset có tiêu chí riêng |
| Velocity / Breakout | Heuristic từ stars trong kỳ và ước tính stars/ngày; chưa xác nhận tuổi repo, nguyên nhân tăng stars hoặc khả năng tăng tiếp |
| Match Score | Điểm heuristic 0–100 theo sở thích; ký hiệu `% Match` chưa phải xác suất phù hợp |
| Thay thế thương mại | Dấu hiệu định vị/so sánh trong mô tả hoặc README; chưa xác nhận chất lượng, tính năng hay chi phí tương đương |
| Grounding Score | Mức đáp ứng quy tắc về cấu trúc phân tích và dấu trích dẫn; chưa xác minh nội dung từng nhận định |

Bộ chấm Grounding xét sự hiện diện của trích dẫn, giới hạn, đề xuất đánh giá,
thông tin còn thiếu và một số từ ngữ tuyệt đối hóa; điểm được chấm trong khoảng
40–100. Bộ xử lý có thể làm mềm từ ngữ và thêm lưu ý chung khi thiếu giới hạn.
Hiện bộ chấm chưa kiểm tra ID `[S1]` có trong danh sách nguồn hoặc nội dung
nguồn có chứng minh nhận định hay không. Điểm cao vẫn có thể chứa thông tin sai.
Khi đọc báo cáo, đối chiếu đoạn trích với nguồn và kiểm chứng các nhận định
quan trọng trên môi trường dự định dùng.

### Phân tích thường và sâu

Chế độ thường đọc README từ cache trên đĩa `.cache/` tối đa 24 giờ mặc định.
Có thể cấu hình TTL bằng `GH_TRENDING_README_CACHE_TTL` (giây), hoặc dùng
`--refresh-cache` để thử tải README mới. Nếu tải mới thất bại, cache cũ được
dùng fallback và gắn trạng thái stale, thời điểm tải cùng tuổi cache. Chế độ
sâu yêu cầu tải lại README và không fallback sang cache cũ.
Chế độ sâu thêm metadata GitHub và tối đa 3 tài liệu văn bản được README liên
kết trong cùng repo. Khi AI được bật, chế độ sâu còn lấy cây thư mục và tối đa
2 file cấu hình/điểm vào chương trình, ví dụ `pyproject.toml`, `package.json`
hoặc `main.py`. Đây là phần code được chọn theo danh sách ưu tiên; nội dung
nguồn tiếp tục được giới hạn theo ngân sách ngữ cảnh. Công cụ chưa đọc toàn bộ
code và không tự thu thập tài liệu ngoài repository. Nguồn tải thất bại và
khoảng trống bằng chứng được ghi rõ.

Trong cả lượt thường và sâu có bước tải README, pipeline còn thử lấy release
mới nhất qua GitHub API, fallback sang tag khi không có release, và lấy thông
tin hoạt động cộng đồng. Dữ liệu này được bổ sung sau bước phân tích để hiển
thị riêng, chưa tự động được đưa vào ngữ cảnh AI. Cache release/hoạt động chưa
có TTL; chế độ sâu bỏ qua cache này, còn `--refresh-cache` chỉ làm mới README.
Không tải được dữ liệu chưa đủ để kết luận repo không có release hoặc ngừng
hoạt động.

### Heuristic và AI

Mặc định dùng heuristic: trích nội dung từ tài liệu, có thể giữ tiếng Anh.
AI hỗ trợ **DeepSeek, OpenAI, Gemini và API tương thích OpenAI (`custom`)**.
Xem [Cấu hình AI](CAU_HINH_AI.md) để tra bảng provider/key/model/base URL, thứ
tự ưu tiên, ví dụ PowerShell và giới hạn truyền cấu hình cho server/lịch chạy.

`--ai`, `--provider` cụ thể, key truyền qua cờ hoặc `--base-url` có giá trị đều
có thể bật AI. Chỉ đặt key môi trường, `--model`, `--deep` hoặc `--provider auto`
chưa bật AI cho CLI. Trong pipeline phân tích danh sách, thiếu key, API lỗi
hoặc kết quả sai schema sẽ dùng heuristic và ghi cảnh báo ở stderr của terminal.
Tên engine/model thực sự tạo kết quả được ghi trong `engine_used`.

```bash
# Đặt key Gemini trong môi trường và chọn rõ provider
export GEMINI_API_KEY="your_api_key_here"
python3 gh_trending.py --serve --deep --ai --provider gemini
```

Trong dashboard, checkbox **Dùng AI cho cả danh sách tìm kiếm** mặc định tắt;
khi tắt, tìm kiếm không gọi AI mới cho cả danh sách dù server có `--ai`.
Dashboard có thể khôi phục bản phân tích AI đã lưu tối đa 24 giờ. Nút AI trên
từng thẻ và Q&A dùng lựa chọn trong **⚙️ Tùy chọn**, có thể gọi API dù server
không khởi động với `--ai` khi chọn provider AI cụ thể. Nút từng thẻ dùng đúng
provider/model đã chọn; **Mặc định server** giữ cấu hình server và báo lỗi nếu
AI chưa bật. **Chỉ Heuristic** vô hiệu hóa nút AI từng thẻ và dùng heuristic
cho Q&A. Cấu hình custom cũ không được gửi khi chọn provider khác.

Tìm kiếm/heuristic gửi request tới GitHub. AI gửi nội dung nguồn được chọn và
mẫu phân tích vào API riêng của provider, có thể phát sinh phí theo tài khoản.
Nút AI riêng báo lỗi trên dashboard khi thất bại; Q&A có thể fallback heuristic,
nên cần xem engine thực sự trả lời.

## 6. Watchlist

Chỉnh `watchlist.json`: `keywords`, `languages`, `categories` là các danh sách
sở thích. Server đọc cấu hình lúc khởi động; sửa file xong cần chạy lại server.
Dashboard hiển thị Match Score và có checkbox lọc project điểm lớn hơn 0.
CLI dùng `--watchlist` để chấm điểm/ưu tiên hoặc `--match` cho từ khóa tức thì.

```bash
python3 gh_trending.py --watchlist --since weekly
python3 gh_trending.py --match "agent,rag,rust"
```

## 7. CLI và xuất tài liệu

```bash
python3 gh_trending.py --help
python3 gh_trending.py --lang python --since weekly --limit 5
python3 gh_trending.py --deep --limit 5 -o deep_report.md
python3 gh_trending.py --web --watchlist
python3 gh_trending.py --json > results.json
python3 gh_trending.py --min-maturity beta --alt
python3 gh_trending.py -i
```

`--web`/`--html` sinh snapshot `trending_dashboard.html`: lọc dữ liệu có sẵn,
không tìm project mới trên GitHub. `--serve` cung cấp dashboard tìm kiếm live.
`-o` xuất Markdown; `--json` xuất dữ liệu phân tích. `--no-readme` chỉ phân tích
mô tả và không kết hợp với `--deep`. CLI Trending lấy giới hạn từ scraper;
quy tắc xếp toàn trang theo stars mới trước giới hạn áp dụng cho dashboard live.

Menu `-i`: nhập số để xem repo, `o 1` mở repo, `w` mở snapshot, `q` thoát;
`ask 1 <câu hỏi>` hỏi theo README/bản phân tích bằng heuristic. Menu hiện chưa
nhận cấu hình AI của bước phân tích danh sách, kể cả khi chạy với `--ai`.
Trong chế độ `--serve`, dùng form để chọn từ khóa/ngôn ngữ/số lượng; các cờ
lọc CLI như `--alt`, `--match`, `--since`, `--limit` không cấu hình form server.

## 8. Cấu hình môi trường

| Biến | Mục đích |
|---|---|
| `GITHUB_TOKEN` | Tùy chọn cho GitHub Search và star history; không làm kết quả trở thành repo private |
| `AI_PROVIDER` | Chọn provider khi AI được bật: `auto`, `deepseek`, `openai`, `gemini`, `custom`; biến này tự nó chưa bật AI |
| Key/model/base URL của từng provider | Xem bảng dùng chung trong [Cấu hình AI](CAU_HINH_AI.md#2-provider-api-key-model-và-endpoint) |
| `GH_TRENDING_PYTHON` | Chọn interpreter cho launcher `./trending` |
| `GH_TRENDING_README_CACHE_TTL` | TTL README cache tính bằng giây; mặc định `86400` |

`.env.example` chỉ là mẫu, chương trình **không tự nạp `.env`**. Đặt biến trong
môi trường terminal trước khi chạy. Với server/lịch chạy, dùng biến môi trường
cho key và base URL. Dashboard có thể ghi đè theo request bằng key tạm trong
**⚙️ Tùy chọn**; key này lưu trong `sessionStorage` của tab. Xóa key tạm không
xóa key môi trường của server.

## 9. Luồng xử lý và cấu trúc mã

Dashboard → `POST /api/search` → kiểm tra input → GitHub Trending/Search →
phân tích tối đa 4 project song song → bổ sung lịch sử stars cho Search → JSON → thẻ.
Server nhận tối đa 2 request phân tích cùng lúc; lượt dư nhận thông báo bận.

| File | Vai trò |
|---|---|
| `gh_trending.py`, `trending` | CLI và launcher |
| `src/search_server.py` | HTTP local, truy vấn, điều phối phân tích |
| `src/scraper.py` | Thu thập/parser Trending và TLS |
| `src/growth.py` | Lịch sử stars, gom cửa sổ thời gian, cache |
| `src/fetcher.py`, `src/research.py` | README/cache, metadata và tài liệu liên kết |
| `src/analyzer.py` | Model dữ liệu, heuristic và adapter AI DeepSeek/OpenAI/Gemini/custom |
| `src/maturity.py`, `src/alternatives.py`, `src/watchlist.py` | Nhãn đánh giá và điểm sở thích |
| `src/html_dashboard.py`, `src/formatter.py` | Dashboard, terminal, Markdown |
| `tests/` | Kiểm tra tự động |

Server kiểm tra Host/Origin local; không phục vụ file workspace hoặc key.
HTML escape dữ liệu repo và JSON nhúng; nội dung tài liệu không được thực thi.

## 10. Kiểm tra và xử lý lỗi

```bash
python3 -m unittest discover -s tests -q
```

Bản mã nguồn trước đóng gói đạt 45 kiểm tra. Kiểm tra tự động dùng dữ liệu mock,
không đảm bảo GitHub/Gemini luôn hoạt động hoặc trả cùng kết quả trong tương lai.

| Hiện tượng | Cách xử lý |
|---|---|
| Không vào được dashboard | Chạy server, kiểm tra đúng port và `127.0.0.1` |
| Nút tìm chỉ lọc danh sách cũ | Đang mở snapshot; chạy `--serve` |
| GitHub giới hạn/từ chối | Đợi rồi thử lại; tùy chọn cấu hình `GITHUB_TOKEN` |
| Tăng trưởng chưa có dữ liệu | API lỗi hoặc thiếu lịch sử; không suy ra project không tăng |
| Nội dung còn tiếng Anh | Heuristic giữ nội dung gốc; bật AI nếu cần diễn giải |
| Thiếu nguồn/README | Xem research gaps và kiểm tra kết nối/repo gốc |
| Lỗi TLS | Cấu hình chứng chỉ Python; không tắt xác minh TLS |

## 11. Thành phần ZIP

ZIP chứa mã nguồn, tests, launcher, watchlist, `.env.example`, README,
tài liệu này, tài liệu review/mẫu nghiên cứu và skill tích hợp đi kèm.
Không chứa `.git`, môi trường Python, cache tải về, credentials hoặc báo cáo
HTML/Markdown sinh ở các lượt chạy trước. Có thể tạo lại báo cáo từ CLI.

Chạy `python3 scripts/package_release.py` để tạo lại ZIP cùng manifest SHA-256.
