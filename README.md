# 🔥 GitHub Trending Analyzer (`gh-trending`)

Tài liệu chức năng và bàn giao: [docs/CHUC_NANG_VA_HUONG_DAN.md](docs/CHUC_NANG_VA_HUONG_DAN.md).
Cấu hình AI dùng chung cho CLI/dashboard: [docs/CAU_HINH_AI.md](docs/CAU_HINH_AI.md).
Tạo bản ZIP mã nguồn: `python3 scripts/package_release.py` (đầu ra trong `dist/`).

> Công cụ thu thập các dự án trên [GitHub Trending](https://github.com/trending), đọc tài liệu để giải thích **dự án làm gì, giải quyết bài toán nào và phù hợp để thử nghiệm khi nào**. Nguyên nhân đang thịnh hành chỉ có thể kết luận khi có bằng chứng ngoài số stars.

---

## ✨ Tính năng nổi bật

- 🚀 **Zero-Dependency:** Chạy trực tiếp bằng thư viện chuẩn của Python 3 (không cần cài thêm bất kỳ package ngoài nào).
- 💡 **Nhận diện định vị thay thế thương mại (Alternative to...):** Tìm dấu hiệu trong mô tả/README về việc thay thế sản phẩm như `ElevenLabs`, `Notion`, `Datadog`, `Cursor`, `Postman`, `Firebase`; chưa kiểm chứng mức tương đương về tính năng, chất lượng hoặc chi phí.
- ⚡ **Tín hiệu tăng stars (Breakout & Velocity Score):** Xếp nhóm theo stars trong kỳ và ước tính stars/ngày (`🔥 Breakout Star`, `⚡ High Velocity`, `🏛️ Established Giant`); nhãn không xác nhận tuổi repo hoặc nguyên nhân tăng stars.
- 🎯 **Cá nhân hóa theo sở thích (Watchlist & Match Score):** Cấu hình từ khoá, ngôn ngữ, chuyên mục trong `watchlist.json` để chấm điểm heuristic 0–100 và ưu tiên hiển thị. Ký hiệu `% Match` trên giao diện là điểm quy đổi, chưa được hiệu chỉnh thành xác suất phù hợp.
- 🏷️ **Phân loại loại Repository (Repo Type Taxonomy):** Tự động phân biệt bản chất dự án (`🛠️ Tool / App`, `📦 Library / SDK`, `🧠 AI Model / Weights`, `📚 Khóa học / Tài liệu`, `📋 Awesome List`, `📊 Dataset / Benchmark`) và áp dụng tiêu chuẩn đánh giá riêng, tránh đánh giá nhầm khóa học thành phần mềm sản xuất.
- 🔎 **Tín hiệu độ hoàn thiện (Maturity):** Hiển thị dấu hiệu trong README; trạng thái thiếu dữ liệu được giữ riêng, còn tín hiệu triển khai không đồng nghĩa đã xác minh production.
- 🛠️ **Trích xuất Tech Stack & Lệnh chạy thử nhanh (Quick Run):** Nhận diện từ khóa công nghệ và trích lệnh cài/chạy từ README (`docker run`, `pip install`, `npm`, `cargo`). Lệnh chưa được chạy thử; cần đọc điều kiện cài đặt trong nguồn.
- 🕰️ **Bộ nhớ quỹ đạo & Lịch sử (SQLite Temporal Memory):** Tự động ghi nhớ snapshot phân tích, nhận diện dự án mới nổi lần đầu (`🌱 Mới xuất hiện`) và dự án quay trở lại (`🔄 Đã gặp N lần`).
- 👥 **Vòng phản hồi & Tự học sở thích (Adaptive Watchlist):** Đánh giá trực quan 👍/👎, gắn trạng thái nghiên cứu (`🔖 Muốn thử`, `✅ Đã thử`, `⏭️ Bỏ qua`) và tự động học từ khóa, ngôn ngữ bạn yêu thích để cập nhật watchlist.
- 📚 **Cơ sở tri thức tự tiến hóa (Dynamic Knowledge Base):** Tự động nhận diện và nạp thêm các sản phẩm thương mại mới vào từ điển tri thức nội bộ mỗi khi quét qua repo mới.
- 🧠 **Bộ máy phân tích tác dụng kép (Dual Engine):**
  - **Heuristic Engine (Mặc định):** Tự động phân tích cấu trúc README, trích xuất tính năng, chuyên ngành phù hợp, bài toán thực tế và phân loại tự động mà không cần API key.
  - **AI Engine (DeepSeek / OpenAI / Gemini / Custom):** Dùng API của provider đã chọn để tổng hợp bằng tiếng Việt. `--ai`, provider cụ thể, key truyền qua cờ hoặc `--base-url` đều có thể bật AI; xem [cấu hình và điều kiện gọi API](docs/CAU_HINH_AI.md).
- 🎨 **Giao diện đa dạng:**
  - **Terminal Card View:** Hiển thị thẻ bo viền màu sắc ANSI đẹp mắt với đầy đủ huy hiệu trạng thái.
  - **Interactive Mode (`-i`):** Menu tương tác chọn repo xem chi tiết hoặc mở thẳng trên trình duyệt.
  - **Dashboard HTML (`--web` / `--serve`):** Giao diện Dark theme sang trọng, hỗ trợ tìm kiếm trực tiếp, lọc trạng thái nghiên cứu, độ chín, bứt phá, thay thế thương mại, đồng bộ sở thích và nút Copy lệnh nhanh.
  - **Markdown Export (`-o report.md`):** Xuất tài liệu tóm tắt phục vụ lưu trữ hoặc chia sẻ.
- 🤖 **Tích hợp sẵn Antigravity Skill:** Có thể gọi tự nhiên ngay trong chat với trợ lý AI (ví dụ: *"Phân tích github trending hôm nay"*).

---

## 💻 Cách sử dụng nhanh

### 1. Phân tích Trending hôm nay (mặc định Top 10)
```bash
./trending
```
*(hoặc `python3 gh_trending.py`)*

### 2. Tìm các giải pháp thay thế mã nguồn mở cho SaaS thương mại (Alternative)
```bash
# Chỉ hiển thị dự án có dấu hiệu định vị thay thế phần mềm thương mại
./trending --alt
```

### 3. Ưu tiên xếp hạng theo danh sách sở thích (Watchlist)
```bash
# Đọc sở thích từ watchlist.json và chấm điểm heuristic (0–100)
./trending --watchlist

# Hoặc chấm điểm/lọc tức thì theo từ khóa tùy ý:
./trending --match "agent,rag,rust"
```

### 4. Lọc theo độ "chín" của dự án (Maturity)
```bash
# Chỉ xem dự án có nhiều tín hiệu triển khai trong README (chưa xác minh)
./trending --min-maturity production

# Xem dự án có tín hiệu phát triển hoặc triển khai trong README (chưa xác minh)
./trending --min-maturity beta
```

Các mức này chỉ dựa trên dấu hiệu trong README, chưa xác minh CI, license áp
dụng, độ ổn định hoặc bảo mật. Thiếu dữ liệu được giữ ở mức `unknown`; các loại
course/list/dataset được đánh giá riêng.

### 5. Lọc theo loại Repository (Repo Type)
```bash
# Chỉ xem các công cụ / CLI / ứng dụng
./trending --type tool

# Xem thư viện / SDK
./trending --type library

# Xem tài liệu học tập / khóa học
./trending --type course

# Xem danh mục tài nguyên chọn lọc (Awesome Lists)
./trending --type awesome

# Xem mô hình / trọng số AI (Weights/GGUF/SafeTensors)
./trending --type model
```

### 6. Mở Dashboard HTML trực quan trên trình duyệt
```bash
./trending --web --watchlist
```
Lệnh này sẽ tự động sinh file `trending_dashboard.html` kèm các bộ lọc loại dự án, độ chín, bứt phá, sao chép lệnh chạy nhanh và mở tab mới trên trình duyệt.

### 7. Lọc theo ngôn ngữ & thời gian
```bash
# Xem trending tuần này của Python
./trending --lang python --since weekly

# Xem trending hôm nay của Rust (Top 5)
./trending --lang rust --limit 5

# Mốc thời gian hỗ trợ: daily (ngày), weekly (tuần), monthly (tháng)
./trending --since monthly --limit 10
```

### 8. Bật chế độ menu tương tác (Interactive)
```bash
./trending -i
```
Trong chế độ này, bạn có thể:
- Gõ số thứ tự (ví dụ: `1`, `2`) để xem chi tiết dự án.
- Gõ `o 1` để mở trực tiếp repo số 1 trên GitHub.
- Gõ `w` để mở giao diện Web.

### 9. Xuất báo cáo Markdown
```bash
./trending --since weekly --watchlist -o weekly_report.md
```

### 10. Phân tích bằng AI (DeepSeek, OpenAI, Gemini và API tương thích)

Xem [hướng dẫn cấu hình AI](docs/CAU_HINH_AI.md) để chọn provider, API key,
model, base URL và biết thao tác nào phát sinh request. Model được chọn theo
`--model`, rồi biến model của provider, rồi mặc định của provider đó.

Ví dụ PowerShell trên Windows:

```powershell
$env:DEEPSEEK_API_KEY = "your_deepseek_api_key"
py -3 gh_trending.py --ai --provider deepseek --deep --limit 5
```

Ví dụ macOS/Linux:

```bash
export DEEPSEEK_API_KEY="your_deepseek_api_key"
./trending --ai --provider deepseek --deep --limit 5
```

AI có thể phát sinh phí theo tài khoản provider. Chỉ đặt API key trong môi
trường chưa bật AI cho CLI; chọn provider cụ thể hoặc truyền key/base URL qua
cờ cũng có thể bật AI dù thiếu `--ai`. Với `--serve` và lịch chạy, dùng biến
môi trường cho key/base URL; các giá trị key/base URL qua cờ hiện chưa được
chuyển vào hai luồng đó. Dashboard cho phép chọn AI riêng trong **⚙️ Tùy chọn**.

### 11. Hệ thống AI Dynamic Few-Shot & Tự phản biện (Grounded Self-Critique)

- **Dynamic Few-Shot**: Tra cứu `data/history.db` để lấy bản phân tích repo đã
  bấm 👍 làm ví dụ cho provider đang dùng. Nếu chưa có mẫu phù hợp, dùng bộ mẫu
  trong `src/few_shot.py`; nội dung mẫu cũng được đưa vào request AI.
- **Grounding Score (40–100/100 khi được chấm)**: Kiểm tra bằng heuristic sự
  hiện diện của dấu trích dẫn như `[S1]`, `[S2]`, giới hạn, kịch bản đánh giá,
  thông tin còn thiếu và một số từ ngữ tuyệt đối hóa. Bộ xử lý cũng làm mềm
  một số câu tiếp thị và bổ sung lưu ý chung khi thiếu mục giới hạn.

Điểm Grounding phản ánh cấu trúc và dấu hiệu trích dẫn. Bộ chấm hiện chưa đối
chiếu ID nguồn với danh sách nguồn hoặc xác nhận đoạn nguồn chứng minh từng
nhận định. Điểm cao vẫn có thể đi kèm nhận định sai. Đọc nguồn và thử nghiệm
trên môi trường mục tiêu trước khi quyết định áp dụng.

### 12. Lập lịch tự động định kỳ (Scheduler Automation & Webhooks)
Tự động hóa hoàn toàn quy trình theo dõi GitHub Trending mỗi ngày:
```bash
# Chạy tự động 1 lần, lưu báo cáo Markdown & Dashboard HTML vào reports/:
./trending --schedule-once --since daily --limit 15

# Khởi động Daemon nền chạy tự động mỗi ngày vào lúc 08:00 sáng:
./trending --daemon --daemon-time "08:00"

# Gửi thông báo tóm tắt tới Discord / Slack Webhook:
./trending --schedule-once --webhook "https://discord.com/api/webhooks/..."

# Xuất lệnh tạo Scheduled Task cho Windows Task Scheduler:
./trending --export-task windows

# Xuất dòng cấu hình Crontab cho Linux / macOS:
./trending --export-task cron
```

### 13. Hỏi đáp chuyên sâu trực tiếp với Repo (Interactive Repo Q&A)
Bạn có thể đặt bất kỳ câu hỏi kỹ thuật nào về một repository cụ thể:
- **Trên Web Dashboard**: Bấm nút **💬 Hỏi đáp** trên mỗi thẻ repo để mở khung chat trực tiếp.
- **Trên Terminal**: Vào chế độ tương tác `./trending -i` và gõ:
  ```text
  ask 1 Có chạy offline trên máy cá nhân được không?
  ask 2 So sánh với LangChain thì điểm khác biệt là gì?
  ask 3 Lệnh cài đặt nhanh và cấu hình phần cứng ra sao?
  ```
- **Dashboard**: Q&A dùng AI hoặc heuristic theo lựa chọn trong **⚙️ Tùy chọn**;
  xem engine thực sự trả lời. Heuristic tìm nội dung liên quan trong README và
  bản phân tích; khi thiếu cache, công cụ vẫn thử tải README từ GitHub.
- **Terminal**: Lệnh `ask` hiện dùng heuristic, kể cả khi danh sách được phân
  tích bằng `--ai`; cấu hình AI của bước phân tích chưa được chuyển vào menu.

---

## 🛠️ Cấu trúc thư mục

```
fervent-fermi/
├── trending                  # Shell script chạy nhanh (chmod +x)
├── gh_trending.py            # Entry point chính của CLI
├── SKILL.md                  # Cấu hình Antigravity Skill
├── src/
│   ├── __init__.py
│   ├── scraper.py            # Parser cào dữ liệu từ github.com/trending
│   ├── fetcher.py            # Tải & tiền xử lý README từ GitHub
│   ├── analyzer.py           # Bộ máy phân tích tác dụng (Heuristic + AI Grounded)
│   ├── few_shot.py           # Dynamic Few-Shot Learning (từ SQLite & Benchmark mẫu)
│   ├── grounding.py          # Tự phản biện (Self-Critique), khử hype, tính điểm Grounding
│   ├── history_db.py         # Bộ nhớ dài hạn SQLite lưu vết lịch sử & feedback
│   ├── repo_type.py          # Phân loại chuyên sâu 6 dạng repository
│   ├── alternatives.py       # Nhận diện & học hỏi đối thủ thương mại
│   ├── repo_chat.py          # Hỏi đáp kỹ thuật chuyên sâu (Repo Q&A Engine)
│   ├── scheduler.py          # Bộ lập lịch tự động định kỳ & thông báo webhook
│   ├── formatter.py          # Format thẻ bo màu Terminal & xuất Markdown
│   └── html_dashboard.py     # Sinh giao diện Web Dark-mode & Live Server
├── reports/                  # Thư mục lưu trữ báo cáo tự động định kỳ
├── tests/                    # Bộ kiểm thử tự động
├── .env.example              # Mẫu cấu hình API key
└── README.md                 # Hướng dẫn sử dụng
```

---

## 🧪 Chạy kiểm thử tự động

```bash
python3 scripts/test_offline.py
# Hoặc chạy unittest thông thường:
python3 -m unittest discover tests
```

Trên Windows có thể dùng `python scripts/test_offline.py`. Lệnh này chặn các thao tác phân giải tên và kết nối socket ra ngoài trong tiến trình Python chạy test, vẫn cho phép dashboard thử nghiệm trên loopback. Nếu có thao tác bị chặn, lệnh báo tên bài kiểm thử và trả mã lỗi kể cả khi ứng dụng bắt ngoại lệ. Cơ chế này không kiểm soát tiến trình con hoặc kết nối của thư viện native ngoài các sự kiện audit của Python.

## Phân tích nội dung sâu

```bash
# Đọc README mới + metadata + tối đa 3 tài liệu được README liên kết trong cùng repo
./trending --deep --limit 5 -o deep_report.md

# Bỏ qua cache README trong lượt chạy thường; TTL mặc định 24 giờ
./trending --refresh-cache --limit 5

# AI diễn giải tiếng Việt, giải thích cơ chế và use cases, dẫn nguồn [S1], [S2]
# Dùng API Gemini của bạn; có thể phát sinh phí theo tài khoản provider.
export GEMINI_API_KEY="your_api_key_here"
./trending --deep --ai --provider gemini --limit 5 --web -o deep_report.md
```

Phân tích mới gồm: cơ chế/kiến trúc, ví dụ và cách đánh giá, giới hạn, điều kiện
triển khai/tích hợp, so sánh có căn cứ, các câu hỏi còn thiếu và danh sách nguồn.
Dashboard có mục mở rộng “Phân tích sâu”. JSON chứa thêm các trường tương ứng
và evidence trích từ tài liệu. Báo cáo ghi engine đã thực sự sử dụng.

Không dùng AI: trích nguyên văn các section liên quan (có thể bằng tiếng Anh),
không tự tạo các lời khen hoặc khẳng định thiếu bằng chứng. Dùng AI: tổng hợp
và diễn giải tiếng Việt, nhưng vẫn cần kiểm tra các suy luận và dẫn nguồn.
Công cụ đọc nguồn, chưa chạy code repo hoặc xác minh benchmark.
`--deep` không kết hợp với `--no-readme`; chế độ này đọc README mới, metadata và
tối đa 3 tài liệu văn bản được README liên kết trong cùng repo. Khi kết hợp AI,
công cụ còn lấy cây thư mục và tối đa 2 file cấu hình/điểm vào chương trình,
với giới hạn nội dung đưa vào ngữ cảnh. Chưa đọc toàn bộ source code hoặc tự
thu thập tài liệu ngoài repo.

Khi có bước tải README, pipeline còn thử lấy release mới nhất (hoặc tag nếu
không có release) và thông tin hoạt động cộng đồng để hiển thị riêng sau bước
phân tích. Các dữ liệu đó chưa tự động được đưa vào ngữ cảnh AI hoặc chứng
minh nguyên nhân tăng stars. Cache release/hoạt động chưa có TTL; `--deep`
bỏ qua cache này. `--refresh-cache` chỉ áp dụng cho README.

API GitHub không xác thực có thể rate limit; lỗi nguồn và fallback AI của bước
phân tích được ghi nhận. Chế độ thường dùng cache README
tối đa 24 giờ (có thể đặt `GH_TRENDING_README_CACHE_TTL` theo giây).
`--refresh-cache` thử tải mới; nếu mạng lỗi, cache cũ có thể được dùng lại nhưng
được đánh dấu stale cùng tuổi cache. Chế độ deep yêu cầu tải lại và không fallback.

Provider/model và nội dung gửi API được mô tả trong [cấu hình AI](docs/CAU_HINH_AI.md).
File `.env.example` là mẫu; chương trình đọc biến môi trường, không tự nạp `.env`.

Launcher dùng `python3` trên PATH. Có thể chọn interpreter riêng bằng
`GH_TRENDING_PYTHON=/path/to/python ./trending ...`. Nếu máy thiếu chứng chỉ TLS,
cần cấu hình certificate cho interpreter; công cụ không tắt xác minh TLS.

### Tìm project mới trên GitHub

```bash
./trending --serve
# Mặc định mở http://127.0.0.1:8766/; Ctrl+C để dừng.
# Đọc thêm tài liệu liên kết khi tìm kiếm:
./trending --serve --deep
# Để dùng Gemini: chọn Gemini trong Tùy chọn, nhập khóa hoặc bật Dùng khóa môi trường.
```

Dashboard local có **Từ khóa**, **Số lượng project** (1–30), **Ngôn ngữ**,
**Sắp xếp** (phù hợp nhất / stars / cập nhật), cách khớp một hoặc tất cả từ khóa,
và tùy chọn **Phân tích sâu**. Bấm **Tìm kiếm** hoặc Enter để lấy project mới từ
GitHub Search rồi đọc README/phân tích. Nhiều từ khóa ngăn cách bằng dấu phẩy;
để trống lấy **GitHub Trending**, mặc định hôm nay, xếp theo **số stars mới
trong kỳ từ cao xuống thấp**. Có thể chọn tuần/tháng và lọc theo ngôn ngữ.
Số lượng được áp dụng sau khi xếp hạng toàn danh sách Trending của kỳ đã chọn;
GitHub có thể cung cấp ít project hơn số lượng yêu cầu. Đây là xếp hạng trong
danh sách Trending, không phải toàn bộ repository GitHub hoặc phần trăm tăng trưởng.

Bộ đếm ghi số project đã tải, số đang hiển thị và tổng kết quả GitHub trả về.
Các bộ lọc phía dưới áp dụng lên danh sách vừa tải; **Xóa bộ lọc** không gọi
GitHub thêm. Lỗi mạng/rate limit được hiển thị và giữ danh sách trước đó.
Kết quả GitHub Search không được gắn nhãn tăng trưởng Trending.

Mỗi kết quả tìm theo tên hoặc nội dung README có thêm **tăng trưởng stars hôm nay,
7 ngày và 30 ngày** từ [GitHub Star History API](https://docs.github.com/en/rest/activity/starring#get-repository-star-history).
Đây là stars mới được thêm, không phải tăng trưởng ròng sau khi trừ lượt bỏ star.
Các cửa sổ gồm ngày hiện tại (chưa kết thúc), tính theo ngày của bucket lịch sử;
GitHub không đảm bảo ranh giới ngày trùng UTC. Dữ liệu được cache tối đa 10 phút.
Nếu thiếu lịch sử hoặc API lỗi/giới hạn, kỳ tương ứng ghi **Chưa có dữ liệu**,
không thay bằng 0; tổng stars vẫn hiển thị riêng trên đầu thẻ.

Server chỉ bind `127.0.0.1`, không phục vụ file workspace hoặc API key.
Có thể đổi port bằng `--port 8767`, tắt tự mở tab bằng `--no-browser`.
`GITHUB_TOKEN` tùy chọn được đọc ở server để gửi request tới GitHub; kết quả
luôn giới hạn ở repository công khai. Không cần API key để tìm GitHub và dùng
heuristic. Dashboard có thể gọi AI theo provider trong **⚙️ Tùy chọn** dù server
không có `--ai`. Checkbox **Dùng AI cho cả danh sách tìm kiếm** mặc định tắt;
chỉ bật khi muốn gọi AI cho danh sách. Nút phân tích AI trên từng thẻ và Q&A
có đường gọi riêng. Trending mặc định tắt AI, không khôi phục khóa từ trình duyệt và yêu cầu xác nhận mỗi thao tác có dùng AI. Custom cần URL HTTPS trong `TRENDING_ALLOWED_BASES`. Xem [điều kiện kích hoạt và cách chọn provider](docs/CAU_HINH_AI.md).

Dashboard HTML xuất bằng `--web` vẫn là snapshot và chỉ lọc dữ liệu đã tải.
Muốn lấy project mới trực tiếp từ nút Tìm kiếm, dùng chế độ `--serve`.

### Nhật ký AI

Mở **Nhật ký AI** trên dashboard và bấm **Làm mới** để xem tổng lượt thử gọi mô hình cùng 100 mục gần nhất kể từ khi khởi động server. Mỗi mục ghi thời điểm, tác vụ, provider, tên miền ban đầu và trạng thái. **Đã nhận JSON** chỉ xác nhận phản hồi đọc được, không xác nhận chất lượng phân tích hay chi phí. Nhật ký nằm trong RAM, không chứa khóa, câu hỏi hoặc câu trả lời. Không tính kết quả cache, API tìm kiếm nguồn, embedding Ollama, CLI, lịch chạy hay OpenCode.

### AI Discovery — Tìm theo nhu cầu

Chạy `python gh_trending.py --serve` rồi chọn **AI Discovery** hoặc mở `/#discovery` trên server vừa chạy. Nhập mục tiêu bằng tiếng Việt, ví dụ “Tìm công cụ tối ưu texture khi xuất playable ads bằng Unity và Luna”. Bạn có thể lưu hồ sơ “Unity, Luna Playworks, C#” để rút ngắn các truy vấn sau.

- Chọn GitHub, GitHub Issues, Stack Overflow, Hacker News, tài liệu Playworks hoặc Web. Kho tài liệu trực tiếp dùng các trang Playworks chọn lọc. Web dùng Brave Search, cần biến môi trường `BRAVE_SEARCH_API_KEY`. `GITHUB_TOKEN` giúp tăng hạn mức GitHub. Nguồn bị giới hạn sẽ có cảnh báo; danh sách vẫn giữ các nguồn thành công.
- Chế độ Nhanh / Chuyên sâu / Toàn diện giới hạn lần lượt 30 / 100 / 300 ứng viên, đọc tối đa 3 / 6 / 12 README và trả về tối đa 40 kết quả. Kết quả tìm kiếm công khai được lưu trong bộ nhớ tối đa 15 phút, bài Playworks tối đa 1 giờ. README dùng cache sẵn có.
- Discovery mặc định tắt AI kể cả khi Trending chạy với `--ai`. Chọn DeepSeek, OpenAI hoặc Gemini và nhập khóa cho từng thao tác hoặc chủ động chọn dùng khóa môi trường tương ứng (`DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`). Discovery chỉ dùng URL chính thức của ba dịch vụ này, bỏ qua URL môi trường. Custom cần khóa nhập riêng và URL HTTPS nằm trong `DISCOVERY_ALLOWED_BASES` (danh sách URL gốc cách nhau bằng dấu phẩy, mặc định trống).
- Mỗi lần tìm có dùng AI cần xác nhận tối đa hai lượt gọi có thể tính phí. Thiếu khóa sẽ dừng thao tác; chọn **Tắt AI** để tìm bằng từ khóa. Nếu AI gặp lỗi khi xử lý, Discovery có thể dùng kết quả cục bộ. Discovery không lưu khóa trong trình duyệt. Mỗi lần thử gọi AI ghi thời điểm, provider và tên miền vào terminal, không ghi khóa hoặc nội dung.
- Từ khóa có thể chứa một phần hồ sơ và được gửi đến các nguồn đã chọn. AI nhận mô tả, hồ sơ nếu bật và các trích đoạn công khai. Không nhập bí mật. Điểm phù hợp là ước tính từ nội dung, không chứng nhận khả năng chạy trong dự án.
- Hồ sơ, 20 truy vấn gần nhất, mục đã lưu và danh sách theo dõi nằm trong `localStorage` theo trình duyệt và cổng server. Chọn **Đang theo dõi** rồi chạy lại truy vấn để đánh dấu URL mới. **Trending theo hồ sơ** lọc các dự án Trending đang tải trên dashboard. Không tự chạy tìm kiếm nền hay tự trừ phí AI.
- Có thể chọn thêm Tavily nếu server có `TAVILY_API_KEY`. Brave và Tavily có thể tính phí theo truy vấn.

**Tạo báo cáo** dùng các mục đã chọn để so sánh hoặc tối đa 12 kết quả đầu đang hiển thị. Khi bật AI, thao tác này gửi mục tiêu và các nguồn đã chọn cho nhà cung cấp thêm một lần. Nếu AI không trả về nhận định có mã nguồn hợp lệ, dashboard dùng trích đoạn cục bộ. Hãy đối chiếu nội dung với các liên kết `[S1]`, `[S2]` trước khi áp dụng.

Bạn có thể sửa bản nháp Markdown rồi chọn **Lưu báo cáo**. Báo cáo được lưu vào SQLite cùng cơ sở dữ liệu lịch sử trên máy chạy server. Mở **Thư viện báo cáo**, nhấn **Tìm báo cáo** với ô trống để xem 50 mục gần nhất hoặc nhập từ khóa không dấu. Chọn một mục để sửa hoặc xóa. Nếu đặt `DISCOVERY_EMBED_MODEL` thành tên mô hình đã cài trong Ollama, server gửi nội dung và từ khóa tới Ollama cục bộ ở `127.0.0.1:11434` để hỗ trợ tìm theo ngữ nghĩa.

### Phạm vi tìm kiếm từ khóa

Chọn **Tìm kiếm theo**:

- **Tên project**: tìm trong tên repository (`in:name`), mặc định.
- **Từ khóa bên trong project (README)**: tìm trong nội dung README (`in:readme`),
  phù hợp để tìm chức năng hoặc công nghệ dù tên repo không chứa từ khóa đó.

Phạm vi nội dung hiện là README được GitHub lập chỉ mục, chưa tìm toàn bộ source
code hoặc mọi file trong repository. Khi từ khóa trống, cả hai lựa chọn vẫn lấy
Trending và xếp theo số stars mới trong kỳ giảm dần.
