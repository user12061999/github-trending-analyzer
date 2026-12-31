# 🔥 GitHub Trending Analyzer (`gh-trending`)

Tài liệu chức năng và bàn giao: [docs/CHUC_NANG_VA_HUONG_DAN.md](docs/CHUC_NANG_VA_HUONG_DAN.md).
Cấu hình AI dùng chung cho CLI/dashboard: [docs/CAU_HINH_AI.md](docs/CAU_HINH_AI.md).
Tạo bản ZIP mã nguồn: `python3 scripts/package_release.py` (đầu ra trong `dist/`).

> Công cụ thu thập các dự án trên [GitHub Trending](https://github.com/trending), đọc tài liệu để giải thích **dự án làm gì, giải quyết bài toán nào và phù hợp để thử nghiệm khi nào**. Nguyên nhân đang thịnh hành chỉ có thể kết luận khi có bằng chứng ngoài số stars.

---

## ✨ Tính năng nổi bật

- **V2.6 đang phát triển · [Gợi ý repo từ lịch sử thử](#gợi-ý-repo-từ-lịch-sử-thử)** đã có thay đổi bước đầu ở bộ gợi ý cục bộ. Giao diện và xếp hạng bằng AI chưa hoàn tất; đây chưa phải bản phát hành V2.6.
- **[So sánh hai lần thử](#so-sánh-hai-lần-thử)** giúp bạn xem phiên bản, môi trường và số đo cạnh nhau, kiểm tra mức thay đổi rồi tải kết quả dưới dạng Markdown.
- **[Cần đối chiếu](#kết-quả-thử-cần-đối-chiếu)** tập hợp các kết quả thử cần xem lại theo release đã lưu trong từng dự án. Bạn có thể mở kết quả cũ, tiếp tục kế hoạch đã lưu hoặc tạo bản nháp thử lại.
- **Theo dõi phiên bản GitHub** ghi nhận thay đổi release ổn định của repo đã chọn, rồi đối chiếu với phiên bản và ngày thử đã lưu. [Theo dõi phiên bản](#theo-dõi-phiên-bản-github).
- **V2.2 · Sao lưu và khôi phục dự án** chuyển báo cáo, nguồn, toàn bộ lịch sử thử và lịch theo dõi sang một dự án mới bằng tệp JSON. Có xem trước nội dung trước khi khôi phục. [Sao lưu dự án](#sao-lưu-và-khôi-phục-dự-án).
- **Kết quả và lịch sử thử nghiệm** lưu kết luận, môi trường và số đo trước/sau cho từng lần thử, rồi dùng những ghi nhận đó để gợi ý nguồn trong dự án. Chạy `python gh_trending.py --serve` rồi mở `/#discovery`. [Ghi kết quả thử](#ghi-kết-quả-và-lịch-sử-thử-nghiệm) · [Tạo dự án](#nghiên-cứu-theo-dự-án).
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

Điểm Grounding phản ánh cấu trúc và đối chiếu mã trích dẫn với danh sách nguồn.
Đoạn có mã lạ không được cộng điểm trích dẫn. Mã hợp lệ vẫn có thể đi kèm
nhận định sai. Đọc nguồn và thử nghiệm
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

Cả hai cách chạy đều dùng vùng lưu trữ tạm cho các kiểm thử có ghi dữ liệu. Khi viết test gọi bộ phân tích hoặc server với đường dẫn mặc định, kế thừa `IsolatedStorageTestCase` trong [tests/storage.py](tests/storage.py). Nếu tự định nghĩa `setUp()`, gọi `super().setUp()` trước để chuyển SQLite, cache và watchlist sang thư mục riêng của từng test, kể cả khi dùng nhiều luồng.

[GitHub Actions](.github/workflows/tests.yml) chạy kiểm thử offline trên Linux và Windows với Python 3.11 và 3.14 khi push hoặc mở/cập nhật pull request. Node.js 24 kiểm tra các chức năng sao lưu, theo dõi release, đối chiếu và so sánh lần thử. Có thể chạy thủ công từ mục **Actions → Offline tests → Run workflow**. Bộ kiểm thử Python cần phiên bản 3.11 trở lên vì dùng `unittest.TestCase.enterContext`. Không cần cài package hoặc cấu hình API key.

Chạy bộ kiểm thử JavaScript bằng lệnh sau. Ứng dụng chỉ cần Python để chạy.

```bash
node --test tests/test_discovery_backup_ui.js tests/test_discovery_releases_ui.js tests/test_discovery_review_ui.js tests/test_discovery_trial_comparison.js tests/test_discovery_trial_comparison_ui.js
```

## Phân tích nội dung sâu

```bash
# Đọc README mới + metadata + tối đa 3 tài liệu được README liên kết trong cùng repo
./trending --deep --limit 5 -o deep_report.md

# Thử tải lại README, release và hoạt động cộng đồng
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
minh nguyên nhân tăng stars. Cache release và hoạt động có hạn mặc định 6 giờ.
Đặt `GH_TRENDING_METADATA_CACHE_TTL` theo giây để thay đổi thời hạn.

API GitHub không xác thực có thể rate limit; lỗi nguồn và fallback AI của bước
phân tích được ghi nhận. Chế độ thường dùng cache README
tối đa 24 giờ (có thể đặt `GH_TRENDING_README_CACHE_TTL` theo giây).
`--refresh-cache` thử tải mới README, release và hoạt động cộng đồng. Khi mạng lỗi,
công cụ có thể dùng lại dữ liệu cũ và đánh dấu README là `stale` kèm tuổi cache.
`--deep` bỏ qua cả ba cache này, kể cả khi tải thất bại.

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

### Dashboard V2.5

| Khu vực | Cách dùng |
|---|---|
| Trending | Nhập tên repo, chọn README hoặc chủ đề. Để trống rồi bấm **Tải xu hướng** để xem Trending. Mở **Bộ lọc và công cụ** để lọc danh sách, xem lịch sử repo hoặc sửa watchlist. Biểu đồ sao trên thẻ mặc định thu gọn. |
| AI Discovery (`/#discovery`) | Chọn **Tìm theo nhu cầu** trên Trending để chuyển từ khóa sang Discovery hoặc nhập câu hỏi trực tiếp. Nút hiện số nguồn và trạng thái AI mở phần nguồn, hồ sơ và cấu hình AI. Nhấn **Ctrl + Enter** hoặc **⌘ + Enter** để tìm. |
| Nghiên cứu của tôi (`/#workspace`) | **Đã lưu** gộp bookmark và nguồn trên trình duyệt. Repo trùng URL chỉ hiện một lần. Lọc theo nơi lưu, tiến độ kiểm chứng hoặc tìm không dấu trong tên, mô tả, nhãn và ghi chú bookmark. Các mục **Báo cáo**, **Theo dõi**, **Cần đối chiếu**, **Lịch sử tìm** có đường dẫn riêng `/#reports`, `/#tracking`, `/#review`, `/#history`. |

Mở thẳng Discovery hoặc thư viện sẽ bỏ qua lượt tải Trending ban đầu. Bạn có thể xem lại kết quả và lựa chọn so sánh Discovery khi đổi mục trong cùng trang. Hãy lưu bản nháp báo cáo trước khi tải lại. Các chức năng này dùng server cục bộ, không có trong bản HTML tĩnh.

### Nghiên cứu theo dự án

1. Mở **AI Discovery → ＋ Dự án mới**, đặt tên và điền hồ sơ công nghệ. Ví dụ, dùng `Unity, C#, Luna Playworks` cho dự án playable ads và `Python, Playwright` cho dự án kiểm thử web. Có thể để trống các trường ngoài tên.
2. Thêm **Mục tiêu riêng** như “giảm dung lượng texture” và **Ràng buộc cần kiểm tra** như “HTML5 dưới 5 MB”. Mục tiêu giúp tìm lại kiến thức trên máy. Ràng buộc hiện cạnh gợi ý để bạn tự đối chiếu. Công cụ không tự xác minh điều kiện này.
3. Chọn **Nghiên cứu của tôi → Báo cáo → ＋ Ghi chú mới** để ghi lại cách làm, hoặc [tạo báo cáo từ những nguồn đã chọn](#từ-kết-quả-tìm-kiếm-đến-kết-quả-thử). Khi mở báo cáo đã lưu, dùng **Chuyển tới → Chuyển báo cáo** để chuyển cả nguồn, phiên bản và kết quả thử sang dự án khác.
4. Trong **AI Discovery**, nhập câu hỏi rồi chọn **Tìm trong dự án**. Để trống câu hỏi để dùng mục tiêu và hồ sơ công nghệ đã lưu. Bấm tên gợi ý để mở đúng báo cáo và nguồn. **Tìm giải pháp** cũng hiển thị gợi ý nếu có, đồng thời tìm trực tuyến ở những nguồn bạn chọn.
5. Đổi dự án bằng danh sách trên cùng. **Hồ sơ** cho phép sửa hoặc **Lưu trữ** dự án. Thao tác này giữ dữ liệu và tạm dừng lịch tự động của dự án. Sau khi chọn **Đã lưu trữ → Khôi phục**, vào **Theo dõi** và nhấn **Tiếp tục** cho từng lịch cần bật lại.

**Dữ liệu và quyền riêng tư.** Tên dự án, mục tiêu và ràng buộc nằm trong SQLite trên máy chạy server. Nút **Tìm trong dự án** không gọi dịch vụ tìm kiếm, AI hay Ollama. Bỏ chọn **Dùng hồ sơ** để loại hồ sơ công nghệ khỏi gợi ý và truy vấn trực tuyến. Với dự án có tên, sửa hồ sơ trong tùy chọn tìm kiếm chỉ có hiệu lực trong phiên, còn **Hồ sơ** trên thanh dự án cập nhật bản lưu. Các lịch đã tạo giữ bản sao hồ sơ ban đầu. Mọi dự án dùng chung Bookmark Trending. Dự án giúp tổ chức dữ liệu trên một máy, không cung cấp phân quyền giữa người dùng.

### Gợi ý repo từ lịch sử thử

> **Bản nháp V2.6 đang phát triển.** Các bước dưới đây mô tả luồng dự kiến. Backend gợi ý mới có thay đổi bước đầu; giao diện, xếp hạng bằng AI và kiểm thử riêng chưa hoàn tất.

1. Trong **AI Discovery**, chọn dự án và nhập câu hỏi, ví dụ “nén texture cho Unity”. Mở **Môi trường để tìm kết quả thử trên máy** và điền các trường muốn đối chiếu, chẳng hạn nền tảng `WebGL`. Chọn **Tìm trong dự án**.
2. **Gợi ý từ thư viện** hiển thị tối đa 5 mục, mỗi nguồn một lần. Công cụ đối chiếu từ khóa Việt và Anh với trích đoạn, ghi chú và lịch sử thử. Khi có câu hỏi, mỗi mục phải khớp ít nhất một từ khóa trong câu hỏi đó.
3. Với liên kết trực tiếp đến repo GitHub, xem lý do và số lần thử trên các báo cáo của dự án. Phần thống kê chỉ tính kết quả khớp tất cả trường môi trường đã nhập. Để trống cả ba trường để tính mọi môi trường. **Chưa thử** và **Ghi chú chung** không tính vào lịch sử của repo.
4. Bấm tên repo để xem bản ghi liên quan. Ví dụ, nếu công cụ A từng thất bại trên WebGL và công cụ B cùng khớp từ khóa “texture” đã thành công và được kiểm chứng trên WebGL, thẻ A có thể hiện **Thay thế · owner/repo →**. Bấm vào đó để xem lần thử của B trước khi quyết định.

**Xếp hạng bằng AI (dự kiến, chưa khả dụng)** sẽ là thao tác riêng có xác nhận trước khi gửi dữ liệu. Backend và giao diện cho thao tác này chưa hoàn tất.

**Nâng cấp từ V1.4.** Dừng server cũ và sao lưu thư mục `data/`. Chạy bản mới với cùng `data/history.db`, trình duyệt và cổng. Lần mở đầu tiên bổ sung trường dự án trong SQLite. Báo cáo, lịch và dữ liệu trình duyệt cũ thuộc **Chung**. Tạo dự án mới không tự chuyển hoặc xóa dữ liệu. Giữ lại thư mục `data/` khi thay mã nguồn bằng bản ZIP.

### Ghi kết quả và lịch sử thử nghiệm

1. Mở một báo cáo, chọn nguồn trong **Kết quả thử của bạn** hoặc chọn **Ghi chú chung**. Nhập phiên bản công cụ, ngày thử và ghi chú để lần sau có thể tái hiện. Phần môi trường gồm runtime/toolchain, nền tảng và thiết bị/hệ điều hành. Ví dụ, ghi phiên bản Unity và Luna đang dùng, `WebGL`, cùng thiết bị Android đã thử.
2. Chọn kết quả **Chưa thử**, **Thành công**, **Thành công một phần**, **Thất bại** hoặc **Chưa kết luận**. Dấu **Tôi đã kiểm chứng kết quả này** xác nhận ghi nhận của bạn. Một lần thất bại cũng có thể được kiểm chứng.
3. Thêm tối đa 8 số đo, mỗi dòng có tên, đơn vị, giá trị trước/sau và chiều mong muốn giảm, tăng hoặc trung lập. Dùng cùng đơn vị và cùng điều kiện đo cho một dòng. Ví dụ giả định, build từ `7.2` xuống `4.8 MB` có chênh lệch `−2.4 MB`, khoảng `−33.3%`. Khi giá trị trước bằng 0, hệ thống chỉ hiện chênh lệch tuyệt đối. Phần trăm thay đổi và chiều mong muốn giúp đọc số đo, còn kết luận do bạn chọn.
4. Bấm **Lưu báo cáo và kết quả thử**. Khi kết quả thay đổi, hệ thống thêm một bản ghi lịch sử và giữ nguyên các bản đã lưu trước đó. Chỉ sửa tiêu đề hoặc nội dung báo cáo sẽ giữ nguyên lịch sử thử. Chọn **Lần thử mới** để ghi một lần chạy khác, kể cả khi kết quả giống lần trước. Nếu tab khác vừa cập nhật lần thử, hệ thống yêu cầu mở lại báo cáo trước khi lưu để tránh ghi đè kết quả mới.
5. Mở lịch sử để xem lại kết quả, phiên bản, môi trường và số đo của từng lần. **Dùng làm mẫu** chép một lần cũ vào bản nháp mới để bạn sửa rồi lưu. Chuyển báo cáo sang dự án khác sẽ chuyển cùng toàn bộ lịch sử của nó.

**Dữ liệu cũ.** Khi mở V2.1 bằng cơ sở dữ liệu V2.0, phiên bản, ghi chú và trạng thái xác nhận được giữ lại trong lịch sử. Các mục đã có nội dung hoặc đã xác nhận mang kết quả **Chưa kết luận**. Ngày thử và môi trường chưa từng nhập tiếp tục để trống. Hệ thống không suy kết quả từ câu chữ trong ghi chú.

Kết quả, số đo, môi trường và lịch sử nằm trên máy, được lưu riêng theo báo cáo và nguồn. Chúng phục vụ tra cứu và gợi ý cục bộ, không được gửi trong yêu cầu AI tạo báo cáo. Công cụ không tự chạy phần mềm hoặc đo dự án thay bạn. Hãy lưu bản nháp trước khi tải lại trang.

### So sánh hai lần thử

1. Mở **Nghiên cứu của tôi → Báo cáo**, chọn báo cáo và nguồn cần kiểm tra rồi mở **Lịch sử lần thử**. Cần hai bản ghi đã lưu có kết quả khác **Chưa thử**. Bấm **Xem thêm** nếu cần tìm lần thử cũ hơn.
2. Chọn một lần làm **Mốc gốc**, chọn lần còn lại ở **Đối chiếu**, rồi bấm **So sánh**. Dùng **Đổi vị trí** để đổi mốc tính chênh lệch.
3. Đọc hai giá trị **Sau** của từng chỉ số. Ví dụ, nếu dung lượng build sau tối ưu là 5,8 MB ở bản gốc và 4,2 MB ở bản đối chiếu, dung lượng giảm 1,6 MB (khoảng 27,6%). Nếu giá trị gốc bằng 0, bảng chỉ tính chênh lệch tuyệt đối.
4. Bấm **Tải Markdown** để lưu bảng so sánh kèm ghi chú của cả hai lần thử. Việc so sánh và xuất tệp diễn ra trên máy, không gọi AI hoặc GitHub và không sửa lịch sử.

Dashboard chỉ tính chênh lệch khi hai lần thử ghi đủ và trùng cả ba trường môi trường (công cụ và phiên bản, nền tảng, thiết bị và hệ điều hành). Mỗi chỉ số cũng phải ghép được với đúng một chỉ số cùng tên, đơn vị và chiều đánh giá. Khi thiếu dữ liệu hoặc điều kiện đo khác nhau, bảng vẫn hiện các giá trị đã ghi kèm lý do chưa thể so sánh.

### Sao lưu và khôi phục dự án

1. Chạy dashboard bằng `--serve`, mở **AI Discovery**, chọn dự án rồi bấm **Sao lưu / Khôi phục**. Lưu các bản nháp đang sửa trước khi xuất để đưa thay đổi mới nhất vào bản sao.
2. Xuất dự án hiện tại thành tệp JSON. Tệp gồm hồ sơ dự án, báo cáo, trích đoạn nguồn, toàn bộ lịch sử thử và lịch theo dõi cùng mốc so sánh, nhật ký thay đổi. Các mục **Lưu trên trình duyệt**, lịch sử tìm và theo dõi thủ công của dự án trong trình duyệt hiện tại cũng được kèm theo. Hồ sơ riêng trên trình duyệt của **Chung** được kèm khi xuất **Chung**.
3. Trên máy hoặc trình duyệt nhận, mở **Sao lưu / Khôi phục**, chọn tệp rồi xem trước tên dự án và số lượng báo cáo, nguồn, lần thử, lịch cùng dữ liệu trình duyệt. Giới hạn là **20 MiB** cho một yêu cầu. Tệp lỗi hoặc dùng phiên bản định dạng mới hơn sẽ bị từ chối trước khi nhập.
4. Đặt một tên dự án mới và chọn **Khôi phục thành dự án mới**. Nội dung SQLite được nhập trong một giao dịch; lỗi nhập không để lại dự án dở dang. Dự án và dữ liệu đang có được giữ nguyên. Mọi lịch tự động trong bản khôi phục đều **tạm dừng**; xem lại cấu hình rồi chủ động **Tiếp tục** từng lịch muốn chạy.
5. Dữ liệu trình duyệt được ghi sau khi server đã tạo dự án. Nếu trình duyệt hết dung lượng lưu trữ, dự án trên server vẫn được giữ. Giải phóng dung lượng rồi dùng nút thử lưu lại dữ liệu trình duyệt trong hộp thoại; thao tác này dùng lại chính dự án vừa nhập và không tạo thêm bản sao. Hãy giữ hộp thoại/trang mở cho đến khi thử lại xong.

Bản sao chỉ gồm **một dự án đang chọn** và dữ liệu trình duyệt của dự án đó tại địa chỉ/cổng hiện tại. Bookmark Trending dùng chung, lịch sử phân tích repo toàn cục, cache, API key và cấu hình AI không nằm trong tệp. Nội dung ghi chú, mục tiêu và hồ sơ do bạn nhập vẫn có trong JSON. Xuất, xem trước và khôi phục chạy trên máy, không gọi AI hoặc dịch vụ tìm kiếm. Tổng lịch theo dõi trên server sau khi nhập không được vượt quá 20; nếu vượt, thao tác dừng và giữ nguyên dữ liệu. Tệp JSON dự án khác với bản ZIP mã nguồn. Nếu cần giữ toàn bộ cơ sở dữ liệu, sao lưu riêng thư mục `data/`.

V2.6 tiếp tục dùng định dạng JSON phiên bản 2 của V2.3 và đọc tệp định dạng 1 của V2.2. V2.2 không đọc được tệp định dạng 2. Cả lịch truy vấn và lịch release đều tạm dừng sau khi khôi phục. Danh sách **Cần đối chiếu**, bảng so sánh và gợi ý repo dùng dữ liệu đã lưu, giữ nguyên cấu trúc SQLite và định dạng sao lưu.

### Theo dõi truy vấn Discovery

1. Trong **AI Discovery**, nhập mục tiêu, chọn nguồn và mức nghiên cứu rồi bấm **Theo dõi truy vấn**.
2. Mặc định **Thủ công trên trình duyệt**. Khôi phục và chạy lại truy vấn để thấy URL mới. Các truy vấn từng lưu vẫn ở chế độ này. Muốn tạo lịch độc lập, chọn **Tạo lịch riêng** hoặc chọn chu kỳ 6 giờ, hằng ngày, hằng tuần rồi bấm **Bật lịch tự động**.
3. Xem **Nghiên cứu của tôi → Theo dõi**. Server kiểm tra các lịch đến hạn khi khởi động và sau mỗi vòng chờ 30 giây. Bạn có thể đóng tab. Khi tắt `--serve`, lịch dừng và được kiểm tra lại khi mở server nếu đã đến hạn. Lịch quá hạn chạy một lượt, không chạy bù từng kỳ.
4. Mỗi nguồn lấy lần đọc thành công đầu tiên làm mốc. **Thay đổi** cho biết URL mới và thay đổi trong tiêu đề, mô tả hoặc trích đoạn README. **Xem nguồn có thay đổi** mở các mục này để so sánh hoặc tạo báo cáo. **Đánh dấu đã đọc** chỉ áp dụng đến lượt thay đổi đang xem.
5. **Tạm dừng** ngăn các lượt tự động tiếp theo. Lượt đang chạy có thể hoàn tất. **Kiểm tra ngay** dùng cùng cấu hình và cache, đồng thời tính lại hạn tiếp theo. **Xóa lịch** xóa cả lịch sử thay đổi của lịch đó. Báo cáo và bookmark vẫn được giữ.

Lịch tự động lưu câu hỏi, mức nghiên cứu, nguồn, bản sao hồ sơ nếu dùng và kết quả trong `data/history.db`. Từ khóa được gửi tới các nguồn đã chọn trong GitHub, GitHub Issues, Playworks Docs, Stack Overflow và Hacker News. Việc kiểm tra dùng hạn mức nguồn và có thể dùng `GITHUB_TOKEN` trên server. Lịch không lưu khóa, không gọi AI, Brave, Tavily hoặc webhook. Tránh đưa bí mật vào câu hỏi và hồ sơ.

Tối đa 20 lịch, tính chung với lịch release. Mỗi lịch truy vấn theo dõi tối đa 40 kết quả mỗi lượt, nhớ 500 URL gần nhất và giữ 100 thay đổi gần nhất. URL mới nghĩa là mới trong phạm vi theo dõi. Thứ hạng, số sao, ngày cập nhật hoặc bản README hết hạn không tự tạo thông báo. Nếu một nguồn lỗi, bản lưu cũ có thể được hiển thị kèm cảnh báo. Các giới hạn tìm kiếm và TTL cache bên dưới vẫn áp dụng.

### Theo dõi phiên bản GitHub

1. Mở báo cáo, chọn nguồn là một repo GitHub rồi bấm **Theo dõi phiên bản**. Chọn chu kỳ 6 giờ, mỗi ngày hoặc mỗi tuần và xác nhận bật lịch. Bạn có thể tạo lịch từ bản nháp; lưu báo cáo và kết quả thử để có dữ liệu đối chiếu.
2. Vào **Nghiên cứu của tôi → Theo dõi** để xem release, tag, ngày phát hành, ghi chú và lần kiểm tra thành công gần nhất. **Kiểm tra ngay**, **Tạm dừng**, **Tiếp tục** và đánh dấu thay đổi đã đọc dùng chung cách thao tác với lịch truy vấn. Lịch chỉ chạy khi server đang mở.
3. Lần đọc thành công đầu tiên tạo mốc. Khi tag hoặc nội dung ghi chú phát hành thay đổi, lịch ghi sự kiện và tăng số mục chưa đọc. Lỗi mạng, giới hạn API hoặc chưa đọc được release giữ nguyên bản tốt gần nhất và hiển thị cảnh báo.
4. Mở lại nguồn trong báo cáo để đối chiếu tag release với phiên bản của **lần thử gần nhất có kết quả**. Báo cáo hiển thị riêng kế hoạch **Chưa thử** nếu có. Chỉ khi ngày phát hành muộn hơn ngày thử, hệ thống mới ghi rằng release được phát hành sau ngày thử. Thiếu phiên bản hoặc ngày sẽ được ghi rõ.

Lịch đọc trực tiếp release ổn định do API GitHub trả về ở endpoint `/releases/latest`, không dùng cache cũ để ghi nhận thay đổi. Lịch không theo dõi tag rời, draft hoặc prerelease và không kiểm kê mọi release trung gian. Trường phiên bản thử là văn bản tự do, nên tag khác chưa chứng minh đó là bản mới hơn hoặc cần nâng cấp. Kết quả, trạng thái kiểm chứng và lịch sử thử không bị sửa. Bạn cần thử lại trên môi trường mục tiêu để xác nhận tương thích.

Mỗi lượt kiểm tra chỉ gửi tên repo tới GitHub, có thể dùng `GITHUB_TOKEN` trên server. Ghi chú, hồ sơ và kết quả thử không đi cùng request. Mở báo cáo chỉ đọc bản lưu trên máy; muốn cập nhật GitHub, dùng lịch hoặc **Kiểm tra ngay**. Lịch release không gọi AI, không gửi webhook hay thông báo hệ điều hành. Sao lưu dự án giữ cả mốc release và sự kiện; các lịch nhập vào luôn tạm dừng.

### Kết quả thử cần đối chiếu

1. Chọn dự án rồi mở **Nghiên cứu của tôi → Cần đối chiếu** (`/#review`). Danh sách dùng lần thử đã lưu gần nhất có kết quả khác **Chưa thử**, kể cả **Chưa kết luận**, của từng nguồn trong từng báo cáo. Cùng repo trong hai báo cáo được đối chiếu riêng.
2. Một nguồn xuất hiện khi đã có bản release ổn định đọc thành công và tag khác phiên bản đã thử, thiếu phiên bản đã thử, hoặc ngày phát hành sau ngày thử đã ghi. Thiếu ngày thử đơn thuần không tạo mục khi tag trùng. Nguồn chưa từng có kết quả thử, **Ghi chú chung**, nguồn ngoài repo GitHub và lịch chưa đọc release thành công không nằm trong danh sách.
3. Mỗi trang có tối đa 25 mục; dùng **Xem thêm** hoặc **Làm mới đối chiếu** để đọc lại dữ liệu trên máy. Bản release giữ lại khi lịch tạm dừng hoặc kiểm tra lỗi vẫn được đối chiếu, kèm trạng thái và cảnh báo. Các thao tác này không gọi GitHub, AI hoặc tự chạy phần mềm.
4. **Mở kết quả thử** mở đúng báo cáo, nguồn và bản ghi lịch sử đang được đối chiếu. Nếu bản ghi mới nhất là một kế hoạch **Chưa thử** có nội dung, bấm **Tiếp tục lần thử** để mở lại phiên bản, ghi chú, số đo và môi trường đã lưu.
5. Nếu chưa có kế hoạch cho đúng tag release, bạn có thể chọn **Tạo bản nháp thử lại**. Bản nháp điền tag và giữ môi trường của mục đang mở, để trống ghi chú, số đo và ngày thử. Trạng thái ban đầu là **Chưa thử**, chưa kiểm chứng và chưa tự lưu. Tag dài quá 120 ký tự cần nhập phiên bản phù hợp bằng tay.
6. Chạy thử trên môi trường mục tiêu, nhập ngày thực tế, kết quả và số đo, rồi bấm **Lưu báo cáo và kết quả thử**. Lần thử mới có kết quả sẽ thay mốc đối chiếu. Mục rời danh sách khi không còn điều kiện cần xem lại. Lưu một kế hoạch **Chưa thử** hoặc đánh dấu sự kiện release đã đọc vẫn giữ mốc cũ.

Đây là lời nhắc từ dữ liệu cục bộ và thông tin bạn nhập. Tag khác không xác định bản nào mới hơn, nhu cầu nâng cấp hoặc khả năng tương thích. Cần thử lại để kết luận cho dự án; công cụ không tự sửa kết quả hoặc trạng thái kiểm chứng đã lưu.

### Đọc lịch sử repo

Trong **Lịch sử**, chọn một repo để xem tối đa 10 lần ghi gần nhất. Các số liệu tính từ dữ liệu đã lưu trong `data/history.db` trên máy chạy server.

| Chỉ số | Cách đọc |
|---|---|
| Lượt ghi (`times_seen`) | Mỗi lần phân tích lưu thành công thêm một bản ghi, kể cả khi dùng lại kết quả AI. Chỉ bản ghi đầu tiên của repo được gắn nhãn **Lần đầu ghi nhận**. |
| Số ngày thấy trên Trending (`trending_days`) | Đếm ngày theo giờ máy chạy ứng dụng. Cùng ngày xem nhiều lần hoặc nhiều kỳ chỉ tính một ngày. GitHub Search và Hacker News không cộng vào đây. |
| Sao gần nhất (`stars_total`) | Tổng sao GitHub đo được gần nhất. Dấu **—** nghĩa là chưa có số đo. Giá trị **0** nghĩa là đã đo được 0 sao. |
| Thay đổi từ đầu (`star_delta`) | Tổng sao GitHub gần nhất trừ tổng đầu tiên, xếp theo thời điểm rồi ID bản ghi. Với 100 → 80 → 110 sao, cột này lần lượt hiện 0, −20 và +10. |

**Hacker News** có các trường riêng `hn_points`, `hn_comments` và `hn_url`. Trong JSON, `stars_total` và `stars_since` của nguồn này là `null`. Lịch sử bỏ qua cả các điểm HN từng lưu trong cột sao ở phiên bản cũ. GitHub Search có tổng sao và có thể có dữ liệu `growth` riêng, còn `stars_since` dành cho GitHub Trending.

### Nhật ký AI

Khi bật AI cho danh sách, nhãn **AI cache** cho biết thời điểm tạo bản phân tích được dùng lại. Repo vẫn được ghi vào lịch sử với số liệu và watchlist của lượt hiện tại. Khi tắt AI cho danh sách, dashboard dùng heuristic. Xem [cách làm mới cache AI](docs/CAU_HINH_AI.md).

Mở **Nhật ký AI** trên dashboard và bấm **Làm mới** để xem tổng lượt thử gọi mô hình cùng 100 mục gần nhất kể từ khi khởi động server. Mỗi mục ghi thời điểm, tác vụ, provider, tên miền ban đầu và trạng thái. **Đã nhận JSON** chỉ xác nhận phản hồi đọc được, không xác nhận chất lượng phân tích hay chi phí. Nhật ký nằm trong RAM, không chứa khóa, câu hỏi hoặc câu trả lời. Không tính kết quả cache, API tìm kiếm nguồn, embedding Ollama, CLI, lịch chạy hay OpenCode.

### AI Discovery — Tìm theo nhu cầu

Chạy `python gh_trending.py --serve` rồi chọn **AI Discovery** hoặc mở `/#discovery` trên server vừa chạy. Nhập mục tiêu bằng tiếng Việt, ví dụ “Tìm công cụ tối ưu texture khi xuất playable ads bằng Unity và Luna”. Bạn có thể lưu hồ sơ “Unity, Luna Playworks, C#” để rút ngắn các truy vấn sau.

- Chọn GitHub, GitHub Issues, Stack Overflow, Hacker News, tài liệu Playworks hoặc Web. Kho tài liệu trực tiếp dùng các trang Playworks chọn lọc. Web dùng Brave Search, cần biến môi trường `BRAVE_SEARCH_API_KEY`. `GITHUB_TOKEN` giúp tăng hạn mức GitHub. Nguồn bị giới hạn sẽ có cảnh báo; danh sách vẫn giữ các nguồn thành công.
- Truy vấn đầu tiên lấy từ câu hỏi hiện tại. Với câu hỏi về Playwright và Python, bạn có thể giữ nguyên hồ sơ Unity/Luna. Khi câu hỏi liên quan đến texture hoặc playable ads, hồ sơ có thể gợi ý truy vấn Playworks và giúp xếp hạng. Chỉ câu hỏi nêu rõ bối cảnh Luna/Playworks mới yêu cầu nguồn có dấu hiệu liên quan đến công nghệ này.
- Chế độ Nhanh / Chuyên sâu / Toàn diện xét tối đa 30 / 100 / 300 ứng viên và trả về tối đa 40 kết quả. Discovery đọc README còn hạn trên đĩa cho mọi repo GitHub trong tập này trước khi lọc. Mỗi chế độ thử tải README cho tối đa 3 / 6 / 12 repo khác, dành 1 / 2 / 4 lượt cho repo chưa có bằng chứng phù hợp nếu có. Mỗi lượt có thể thử nhiều đường dẫn README.
- Phần tóm tắt cho biết số bản lưu còn hạn, số repo đã thử tải và số kết quả chỉ khớp qua README. Mở **Trích README** hoặc **Chỉ khớp trong README** để xem đoạn hỗ trợ. Bản hết hạn giúp ưu tiên tải lại và chỉ được hiển thị khi tải mới thất bại, kèm nhãn hết hạn. Cache tìm kiếm công khai giữ tối đa 15 phút, bài Playworks tối đa 1 giờ. TTL của README mặc định là 24 giờ.
- Discovery mặc định tắt AI kể cả khi Trending chạy với `--ai`. Chọn DeepSeek, OpenAI hoặc Gemini và nhập khóa cho từng thao tác hoặc chủ động chọn dùng khóa môi trường tương ứng (`DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`). Discovery chỉ dùng URL chính thức của ba dịch vụ này, bỏ qua URL môi trường. Custom cần khóa nhập riêng và URL HTTPS nằm trong `DISCOVERY_ALLOWED_BASES` (danh sách URL gốc cách nhau bằng dấu phẩy, mặc định trống).
- Mỗi lần tìm có dùng AI cần xác nhận tối đa hai lượt gọi có thể tính phí. Thiếu khóa sẽ dừng thao tác; chọn **Tắt AI** để tìm bằng từ khóa. Nếu AI gặp lỗi khi xử lý, Discovery có thể dùng kết quả cục bộ. Discovery không lưu khóa trong trình duyệt. Mỗi lần thử gọi AI ghi thời điểm, provider và tên miền vào terminal, không ghi khóa hoặc nội dung.
- Từ khóa có thể chứa một phần hồ sơ và được gửi đến các nguồn đã chọn. AI nhận mô tả, hồ sơ nếu bật và các trích đoạn công khai. Không nhập bí mật. Điểm phù hợp là ước tính từ nội dung, không chứng nhận khả năng chạy trong dự án.
- Trình duyệt ghi nhớ dự án đang chọn, hồ sơ **Chung** và dữ liệu từng dự án trong `localStorage` theo cổng server. Mỗi dự án có 20 truy vấn gần nhất, các mục **Lưu trên trình duyệt** và danh sách theo dõi thủ công riêng. Hồ sơ dự án có tên, Bookmark Trending, báo cáo và lịch tự động nằm trong SQLite. **Trending theo hồ sơ** lọc các dự án Trending đã tải trên dashboard.
- Có thể chọn thêm Tavily nếu server có `TAVILY_API_KEY`. Brave và Tavily có thể tính phí theo truy vấn.

Chạy `python scripts/benchmark_discovery.py` để [đánh giá thứ hạng Discovery ngoại tuyến](docs/DISCOVERY_BENCHMARK.md) trên 20 câu hỏi Việt và Anh. Bộ đo dùng ứng viên cố định và cache tạm, không cần API key.

#### Từ kết quả tìm kiếm đến kết quả thử

1. Trên thẻ GitHub, chọn **Thêm vào Bookmark** để lưu chung với Trending. Trong **Nghiên cứu của tôi → Đã lưu**, chọn bộ lọc **Bookmark Trending** để mở các repo đã lưu. Bạn vẫn có thể lưu riêng các bài viết và repo trên trình duyệt.
2. Đánh dấu 2–3 mục rồi bấm **So sánh** để đọc mô tả, README, từ khóa khớp và giới hạn tương thích cạnh nhau. Trường thiếu dữ liệu được ghi rõ.
3. Bấm **Tạo báo cáo**. Khi chưa chọn mục, dashboard lấy tối đa 12 kết quả đang hiển thị. Bấm `[S1]`, `[S2]` trong bản đọc để xem trích đoạn đã lưu và liên kết gốc. Chọn **Sửa Markdown** nếu cần biên tập.
4. Chọn từng nguồn trong **Kết quả thử của bạn**, nhập phiên bản, môi trường, kết luận và số đo theo [hướng dẫn ghi kết quả thử](#ghi-kết-quả-và-lịch-sử-thử-nghiệm). Chỉ đánh dấu **Tôi đã kiểm chứng kết quả này** sau khi kiểm tra. Khi sửa dữ liệu thử, giao diện bỏ dấu xác nhận để bạn kiểm tra lại. Có thể lưu ghi chú chung cho cả báo cáo.
5. Bấm **Lưu báo cáo và kết quả thử**. Sau khi mở lại server, dùng **Báo cáo liên quan** trong Discovery, **Báo cáo** trên thẻ Trending hoặc **Tìm báo cáo** trong thư viện. **Mở lại các nguồn** khôi phục trích đoạn đã lưu để so sánh, không tải lại GitHub.

Khi bạn bật AI và xác nhận tạo báo cáo, dashboard gửi mục tiêu, tiêu đề và trích đoạn của các nguồn đã chọn cho nhà cung cấp một lần. AI chọn trích đoạn nguyên văn. Nếu mã nguồn sai hoặc văn bản khác đoạn đã cung cấp, hệ thống dùng trích đoạn cục bộ cho nguồn đó. Các suy luận AI trên thẻ tìm kiếm vẫn cần kiểm tra. Phiên bản, ghi chú thử và trạng thái xác nhận được lưu riêng, không đưa vào yêu cầu tạo báo cáo. Báo cáo cũ giữ nội dung và ghi chú đã lưu, có thể thiếu bản chụp nguồn.

Mở **Nghiên cứu của tôi → Báo cáo** để xem 50 mục gần nhất hoặc nhập từ khóa không dấu. Chọn một mục để sửa hoặc xóa. Nếu đặt `DISCOVERY_EMBED_MODEL` thành tên mô hình đã cài trong Ollama, server gửi nội dung và từ khóa tới Ollama cục bộ ở `127.0.0.1:11434` để hỗ trợ tìm theo ngữ nghĩa.

### Phạm vi tìm kiếm từ khóa

Chọn **Tìm kiếm theo**:

- **Tên project**: tìm trong tên repository (`in:name`), mặc định.
- **Chủ đề / Tag** dùng bộ lọc `topic:` của GitHub.
- **Nội dung README** tìm trong README (`in:readme`),
  phù hợp để tìm chức năng hoặc công nghệ dù tên repo không chứa từ khóa đó.

Phạm vi nội dung hiện là README được GitHub lập chỉ mục, chưa tìm toàn bộ source
code hoặc mọi file trong repository. Khi từ khóa trống, cả hai lựa chọn vẫn lấy
Trending và xếp theo số stars mới trong kỳ giảm dần.
