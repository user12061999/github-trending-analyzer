# GitHub Trending Analyzer — Chức năng và hướng dẫn

V2.5 cho phép so sánh hai lần thử của cùng một nguồn và tải kết quả dưới dạng Markdown. Trong **Cần đối chiếu**, bạn có thể tiếp tục kế hoạch đã lưu để thử một release GitHub. Cả hai tính năng dùng dữ liệu trên máy.

## 1. Mục đích

Tìm repository công khai trên GitHub, theo dõi stars mới và đọc tài liệu để
hiểu project làm gì, hoạt động thế nào, phù hợp với ai và còn giới hạn gì.
Công cụ có dashboard local, CLI và xuất báo cáo. Không cần package Python bên ngoài.

## 2. Cài đặt và chạy

Đã kiểm thử trên Python 3.12. Tìm kiếm trực tuyến cần kết nối Internet và chứng chỉ TLS hợp lệ cho Python.
Không cần Node.js, cơ sở dữ liệu hoặc API key ở chế độ mặc định.

Giải nén ZIP, mở terminal trong thư mục `github-trending-analyzer`, chạy:

```bash
python3 gh_trending.py --serve
```

Trên Windows có thể chạy `start_dashboard.bat` hoặc `py -3 gh_trending.py --serve`.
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

Trên dashboard V2.5, chọn **Trending** để tìm repo. Mở **Tùy chọn** để đổi nguồn, kỳ, ngôn ngữ, giới hạn và AI. **Bộ lọc và công cụ** chứa các bộ lọc sau khi tải, watchlist, lịch sử repo và tùy chọn biểu đồ. Nút **Tìm theo nhu cầu** chuyển từ khóa đang nhập sang **AI Discovery** để bạn bổ sung ngữ cảnh rồi nhấn **Ctrl + Enter**.

Trong **AI Discovery**, chọn **＋ Dự án mới** để tách hồ sơ công nghệ, báo cáo, kết quả thử và lịch của từng dự án. Mở **Báo cáo → ＋ Ghi chú mới** để lưu một cách làm. **Tìm trong dự án** tra cứu thư viện trên máy theo câu hỏi hoặc mục tiêu đã lưu. **Tìm giải pháp** gửi truy vấn đến các nguồn đã chọn. Mục tiêu riêng và ràng buộc chỉ dùng trên máy. Tất cả dự án dùng chung Bookmark Trending.

Dữ liệu V1.4 nằm trong **Chung**. Mở báo cáo đã lưu rồi chọn **Chuyển tới** để chuyển cả nguồn và kết quả thử. **Hồ sơ → Lưu trữ** tạm dừng lịch và giữ dữ liệu. Khôi phục dự án xong, chọn **Tiếp tục** cho từng lịch cần chạy lại. [Xem hướng dẫn nâng cấp và cách chọn gợi ý](../README.md#nghiên-cứu-theo-dự-án).

**Nghiên cứu của tôi** (`/#workspace`) tập hợp bookmark, nguồn lưu trên trình duyệt, báo cáo và kết quả thử. Mục **Lịch sử tìm** lưu tối đa 20 truy vấn Discovery trên trình duyệt. Mục **Theo dõi** quản lý truy vấn thủ công và lịch tự động đã bật. Chọn **Theo dõi truy vấn** trong Discovery để lưu thủ công hoặc bật lịch 6 giờ, mỗi ngày hay mỗi tuần. Chỉ lịch tự động đã bật mới chạy khi `--serve` mở. Lịch dùng từ khóa và hạn mức của các nguồn công khai, không gọi AI, Brave hay Tavily. [Xem cách đọc thay đổi và giới hạn lưu trữ](../README.md#theo-dõi-truy-vấn-discovery).

| Điều khiển | Chức năng |
|---|---|
| Từ khóa | Nhập một từ hoặc nhiều từ khóa ngăn cách bằng dấu phẩy |
| Tìm kiếm theo tên project | GitHub Search với `in:name` |
| Chủ đề / Tag | Lọc repo theo `topic:` trên GitHub |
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
thương mại chỉ lọc danh sách đã tải. **Bỏ lọc** xóa các bộ lọc thẻ,
không gọi GitHub và không tự tải danh sách khác. Nếu tìm kiếm lỗi, giữ lại
kết quả trước đó và hiển thị thông báo.

## 4. Tăng trưởng project

| Loại kết quả | Dữ liệu hiển thị |
|---|---|
| Trending | Stars mới trong kỳ ngày/tuần/tháng từ trang GitHub Trending; nhãn velocity theo heuristic |
| Tìm theo tên hoặc README | Tổng stars riêng; stars mới hôm nay, 7 ngày và 30 ngày từ GitHub Star History API |
| Hacker News | Điểm bài đăng và số bình luận. Các trường sao GitHub để trống. |
| Lịch sử | Lượt ghi, số ngày thấy trên Trending, tổng sao gần nhất và thay đổi ròng từ lần đo đầu tiên |

**Lịch sử** tính thay đổi từ hai lần đo tổng sao GitHub đầu và cuối, kể cả khi
kết quả âm. Ví dụ, từ 100 xuống 80 sao sẽ hiện −20. Điểm Hacker News được loại
khỏi phép tính. Nhiều lượt ghi Trending cùng ngày chỉ cộng một ngày. Lượt tìm
GitHub Search và Hacker News vẫn tăng số lượt ghi nhưng không tăng số ngày Trending.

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
Bộ chấm đối chiếu ID như `[S1]` với danh sách nguồn. Mục có mã không tồn tại
không được tính là trích dẫn hợp lệ. Điểm cao vẫn có thể đi kèm nhận định sai.
Khi đọc báo cáo, đối chiếu đoạn trích với nguồn và kiểm chứng các nhận định
quan trọng trên môi trường dự định dùng.

Trong Q&A, mở từng mã dưới câu trả lời để đọc nội dung đã cấp. `[A1]` là bản
phân tích lưu trên máy hoặc thông tin GitHub đã lưu. `[S1]` trong Q&A là README,
các mã `S` tiếp theo có thể là tệp dự án. Khi câu trả lời AI thiếu trích dẫn
hợp lệ, dashboard hiển thị lý do và phương thức thực tế đã trả lời. Việc repo
nhắc đến sản phẩm thương mại chưa đủ để kết luận về giá hoặc quyền sử dụng.

Để [so sánh và lưu kết quả thử](../README.md#từ-kết-quả-tìm-kiếm-đến-kết-quả-thử),
mở AI Discovery trên dashboard chạy bằng `--serve`. Mã trích dẫn trong mỗi
báo cáo được đánh lại theo thứ tự nguồn của chính báo cáo đó.

### Kết quả và lịch sử thử nghiệm V2.1

Trong báo cáo, chọn từng nguồn hoặc **Ghi chú chung** rồi điền phiên bản,
ngày thử và môi trường. Môi trường gồm runtime/toolchain như phiên bản Unity
và Luna, nền tảng như WebGL, cùng thiết bị/hệ điều hành đã thử. Kết luận có
5 mức gồm chưa thử, thành công, thành công một phần, thất bại và chưa kết luận.
Trạng thái **đã kiểm chứng** xác nhận ghi nhận của bạn, kể cả lần thất bại.

Thêm tối đa 8 số đo trước/sau với tên, đơn vị và chiều mong muốn tăng, giảm
hoặc trung lập. Hệ thống tính chênh lệch tuyệt đối và phần trăm thay đổi.
Nếu mốc trước bằng 0 thì phần trăm để trống. Một dòng đo cần dùng cùng đơn
vị và điều kiện thử. Bạn tự chọn kết luận sau khi xem số đo.

Lưu thay đổi của kết quả thử sẽ thêm bản ghi lịch sử. Những bản đã lưu
được giữ nguyên. Chỉ sửa tiêu đề hoặc nội dung báo cáo sẽ giữ nguyên lịch
sử thử. **Lần thử mới** cho phép ghi lại một lần chạy khác. Mở lịch sử rồi
chọn **Dùng làm mẫu** để chép bản cũ vào một bản nháp mới. Khi tab khác
vừa lưu kết quả mới, bạn cần mở lại báo cáo trước khi lưu tiếp.

Mở **Môi trường để tìm kết quả thử trên máy** dưới ô câu hỏi để bổ sung
công cụ, nền tảng và thiết bị. Gợi ý trong dự án đối chiếu những trường
bạn nhập với các lần thử đã lưu. Trường chưa biết hoặc khác môi trường hiện rõ để bạn kiểm tra.
Kết quả chung của báo cáo và kết quả từng nguồn được lưu riêng. Ghi nhận
này chưa xác nhận công cụ tương thích với một môi trường khác.

Khi nâng cấp từ V2.0, dữ liệu thử cũ được giữ lại trong lịch sử. Mục đã có
nội dung hoặc đã kiểm chứng mang kết luận **Chưa kết luận**, còn ngày và
môi trường chưa biết tiếp tục để trống. Dữ liệu này nằm trên máy và không
được gửi trong yêu cầu AI tạo báo cáo. Công cụ không tự chạy phần mềm hay
đo dự án. [Xem các bước nhập kết quả và ví dụ số đo](../README.md#ghi-kết-quả-và-lịch-sử-thử-nghiệm).

### So sánh hai lần thử V2.5

Trong **Báo cáo**, chọn nguồn và mở **Lịch sử lần thử**. Chọn hai lần đã
lưu làm **Mốc gốc** và **Đối chiếu** rồi bấm **So sánh**. Các kế hoạch
**Chưa thử** được loại khỏi danh sách chọn. Bấm **Xem thêm** để tìm bản ghi
cũ hơn hoặc **Đổi vị trí** để đảo chiều so sánh.

Bảng lấy giá trị **Sau** của lần đối chiếu (B) trừ giá trị **Sau** của lần
gốc (A), rồi tính phần trăm thay đổi theo A. Nhãn **Cải thiện** và **Kém hơn**
dựa trên chiều đánh giá bạn đã chọn. Ví dụ, giảm dung lượng là cải thiện
khi bạn chọn **Càng thấp càng tốt**.

| Điều kiện | Cách đọc kết quả |
|---|---|
| Cùng công cụ và phiên bản, nền tảng, thiết bị và hệ điều hành | Bảng tính chênh lệch cho từng cặp chỉ số cùng tên, đơn vị và chiều đánh giá. Tên và đơn vị phân biệt chữ hoa, chữ thường. |
| Một trường môi trường còn trống hoặc khác nhau | Bảng hiển thị các số đo kèm cảnh báo. Kiểm tra lại điều kiện thử trước khi kết luận. |
| Chỉ số bị thiếu, trùng tên gây nhầm lẫn, khác đơn vị hoặc chiều đánh giá | Bảng nêu lý do chưa tính chênh lệch cho chỉ số đó. |
| Giá trị gốc bằng 0 | Chỉ đọc chênh lệch tuyệt đối. |

**Tải Markdown** lưu cả ghi chú của hai lần thử vào tệp. So sánh và xuất
tệp không sửa bản ghi, không gọi GitHub hay AI.
[Xem ví dụ so sánh dung lượng build](../README.md#so-sánh-hai-lần-thử).

### Sao lưu và khôi phục dự án V2.2

Trong **AI Discovery**, chọn dự án rồi mở **Sao lưu / Khôi phục** để xuất
tệp JSON. Bản sao gồm hồ sơ, báo cáo, trích đoạn nguồn, toàn bộ lịch sử thử,
lịch theo dõi cùng mốc so sánh và nhật ký thay đổi của dự án đang chọn.
Các nguồn đã lưu, lịch sử tìm và theo dõi thủ công trong trình duyệt hiện tại
cũng được kèm theo. Khi xuất **Chung**, hồ sơ riêng trên trình duyệt được giữ lại.

Chọn tệp để **xem trước** tên và số lượng mục, nhập tên mới rồi bấm
**Khôi phục thành dự án mới**. Giới hạn mỗi yêu cầu là 20 MiB. Tệp lỗi,
sai định dạng hoặc dùng phiên bản mới hơn bị từ chối. Xem trước không
ghi dữ liệu; lần nhập SQLite được thực hiện trong một giao dịch.
Dự án đang có được giữ nguyên. Lịch khôi phục đều tạm dừng; xem lại cấu hình
rồi vào **Theo dõi** để chủ động **Tiếp tục** từng lịch cần chạy.
Nếu tổng số lịch trên server sau khi nhập vượt 20, thao tác dừng trước khi ghi.

Nếu trình duyệt hết chỗ lưu sau khi server đã nhập thành công, giữ trang
và hộp thoại đang mở, giải phóng dung lượng rồi dùng nút thử lưu lại dữ liệu
trình duyệt. Nút này ghi tiếp vào dự án vừa tạo, không nhập thêm bản sao.
Dữ liệu trên trình duyệt gắn với máy, trình duyệt và địa chỉ/cổng dashboard.

Tệp không chứa Bookmark Trending dùng chung, lịch sử phân tích repo toàn cục,
cache, API key hoặc cấu hình AI. Ghi chú và hồ sơ do bạn nhập vẫn nằm
trong bản sao. Xuất, xem trước và khôi phục không gọi AI hay nguồn tìm kiếm.
Đây là tệp dữ liệu một dự án; ZIP ở cuối hướng dẫn chứa mã nguồn ứng dụng.
[Xem các bước sao lưu và khôi phục](../README.md#sao-lưu-và-khôi-phục-dự-án).

V2.5 tiếp tục xuất định dạng JSON 2 của V2.3 và nhập định dạng 1 của V2.2. Tệp
định dạng 2 cần ứng dụng V2.3 trở lên. Lịch release được giữ cùng mốc,
lần đọc thành công gần nhất và sự kiện, rồi tạm dừng khi khôi phục.
V2.5 giữ nguyên cấu trúc SQLite và định dạng sao lưu. Danh sách **Cần đối chiếu**
và bảng so sánh dùng lại lịch sử đã khôi phục.

### Theo dõi phiên bản V2.3

Trong báo cáo, chọn nguồn là repo GitHub rồi bấm **Theo dõi phiên bản**.
Chọn 6 giờ, mỗi ngày hoặc mỗi tuần, đọc thông tin gửi tới GitHub rồi bật
lịch. Vào **Nghiên cứu của tôi → Theo dõi** để kiểm tra ngay, xem thay đổi,
tạm dừng hoặc tiếp tục. Lịch truy vấn và lịch release dùng chung giới hạn
20 lịch. Chúng chỉ chạy khi server đang mở.

Lần đọc release ổn định thành công đầu tiên tạo mốc. Tag hoặc ghi chú phát
hành thay đổi sẽ tạo sự kiện. Không theo dõi tag rời, draft, prerelease
hay tất cả release trung gian. Lỗi mạng hoặc hạn mức giữ bản tốt gần nhất,
hiện cảnh báo và giữ nguyên mốc thành công. Lịch release lấy dữ liệu mới
từ GitHub, không dùng cache cũ để tạo sự kiện.

Mở nguồn trong báo cáo để đối chiếu release với lần thử gần nhất có kết quả.
Nếu chỉ có kế hoạch **Chưa thử**, báo cáo cho biết chưa có kết quả để đối chiếu.
Tag khác trường phiên bản chỉ là lời nhắc kiểm tra. Công cụ không xếp thứ tự phiên bản
văn bản tự do. Chỉ ghi “phát hành sau ngày thử” khi đủ ngày để xác định.
Ngày hoặc phiên bản thiếu được giữ ở trạng thái chưa biết. Kết quả,
trạng thái xác nhận và lịch sử thử không bị sửa. Lưu thay đổi của lần thử
trước khi đọc đối chiếu mới.

Kiểm tra release chỉ gửi tên repo tới GitHub và có thể dùng `GITHUB_TOKEN`
của server. Nội dung thử, hồ sơ và ghi chú ở trên máy. Xem đối chiếu trong
báo cáo không phát sinh request GitHub hoặc AI. Nhắc nhở xuất hiện trên
dashboard, không gửi webhook hoặc thông báo hệ điều hành.
[Xem hướng dẫn theo dõi phiên bản](../README.md#theo-dõi-phiên-bản-github).

### Kết quả thử cần đối chiếu V2.4

Chọn **Nghiên cứu của tôi → Cần đối chiếu** (`/#review`) để đọc danh sách
của dự án hiện tại, tối đa 25 mục mỗi lượt. **Xem thêm** đọc trang kế tiếp;
**Làm mới đối chiếu** tính lại danh sách. Các thao tác này chỉ đọc dữ liệu
trên máy, không gọi GitHub, AI hoặc chạy công cụ.

Mỗi nguồn trong từng báo cáo dùng lần thử gần nhất có kết quả khác
**Chưa thử**, kể cả **Chưa kết luận**. Nguồn xuất hiện nếu tag release đã
đọc khác phiên bản đã thử, thiếu phiên bản, hoặc ngày phát hành sau ngày
thử. Nếu tag trùng, thiếu ngày đơn thuần không tạo mục. Nguồn chưa có kết
quả thử, ghi chú chung, nguồn ngoài repo GitHub hoặc chưa có bản release
đọc thành công không được đưa vào. Cùng repo ở hai báo cáo vẫn có hai mục.
Lịch tạm dừng hoặc kiểm tra lỗi tiếp tục dùng bản thành công gần nhất và
hiện trạng thái, cảnh báo để bạn biết giới hạn của thông tin.

**Mở kết quả thử** mở đúng báo cáo, nguồn và lần thử đang được đối chiếu.
Từ V2.4.1, nếu bản ghi mới nhất là kế hoạch **Chưa thử** có nội dung, chọn
**Tiếp tục lần thử** để giữ phiên bản, ghi chú, số đo và môi trường đã lưu.
Ví dụ, nếu đã thử `v1` và lên kế hoạch cho `v2`, cả báo cáo và danh sách
đều dùng kết quả `v1` làm mốc và hiển thị riêng kế hoạch `v2`.

**Tạo bản nháp thử lại** chỉ hiện khi chưa có kế hoạch trùng chính xác tag
release đang lưu trên máy. Bản nháp dùng tag đó và giữ môi trường của mục đang mở,
để trống ghi chú, số đo và ngày thử. Trạng thái ban đầu là **Chưa thử**,
chưa kiểm chứng và chưa tự lưu. Tag dài hơn 120 ký tự cần nhập phiên bản
phù hợp bằng tay. Sau khi chạy thử, ghi ngày và kết quả rồi bấm
**Lưu báo cáo và kết quả thử**.

Danh sách thay đổi theo lần thử mới nhất có kết quả. Lưu một kế hoạch
**Chưa thử** không thay mốc cũ; đánh dấu sự kiện release đã đọc cũng không
xóa mục cần đối chiếu. Mục biến mất khi kết quả thử mới không còn thỏa
điều kiện xem lại. Tag khác không chứng minh bản nào mới hơn, phải nâng
cấp hoặc tương thích. Kết luận cần dựa vào lần thử trên môi trường mục tiêu.
[Xem các bước đối chiếu](../README.md#kết-quả-thử-cần-đối-chiếu).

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
thị riêng, chưa tự động được đưa vào ngữ cảnh AI. Cache release và hoạt động
có hạn mặc định 6 giờ. Chế độ sâu bỏ qua cache này. Cờ `--refresh-cache` thử
tải lại cả README, release và hoạt động, có thể dùng dữ liệu cũ khi gặp lỗi.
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

Trên dashboard, **Dùng AI cho cả danh sách tìm kiếm** mặc định tắt. Khi tắt,
danh sách dùng heuristic dù server có `--ai`. Khi bật và xác nhận, dashboard có
thể dùng lại kết quả AI phù hợp trong 24 giờ. Nhãn **AI cache** ghi thời điểm
tạo kết quả. Các chỉ số và lịch sử vẫn cập nhật theo lượt hiện tại. Chọn
**Phân tích sâu** hoặc chạy server với `--refresh-cache` để bỏ qua cache AI.
Nút AI từng thẻ luôn yêu cầu phân tích mới. Nút này và Q&A dùng provider trong
**⚙️ Tùy chọn**. **Chỉ Heuristic** vô hiệu hóa nút AI từng thẻ và dùng heuristic
cho Q&A.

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
| `GH_TRENDING_METADATA_CACHE_TTL` | Thời hạn cache release và hoạt động cộng đồng tính bằng giây, mặc định `21600` |

`.env.example` chỉ là mẫu, chương trình **không tự nạp `.env`**. Đặt biến trong
môi trường terminal trước khi chạy. Với lịch chạy, cấu hình khóa và địa chỉ
dịch vụ qua biến môi trường. Trên dashboard, nhập khóa cho một thao tác trong
**⚙️ Tùy chọn** hoặc chọn **Dùng khóa môi trường** cho provider tích hợp.
Dashboard xóa khóa nhập riêng khỏi ô nhập sau khi bạn xác nhận.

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
| `src/discovery.html`, `src/discovery_workspace.py` | Discovery, nguồn đã lưu, báo cáo, kết quả thử |
| `src/discovery_projects.js`, `src/discovery_recommendations.py` | Chọn dự án, quản lý hồ sơ và tìm gợi ý từ thư viện trên máy |
| `src/discovery_trials.js`, `src/discovery_trials.py` | Nhập kết quả, số đo, môi trường và lưu lịch sử thử nghiệm |
| `src/discovery_trial_comparison.js` | So sánh số đo giữa hai lần thử và tạo bảng Markdown |
| `src/discovery_backup.js`, `src/discovery_backup.py` | Xuất, xem trước và khôi phục bản sao JSON của từng dự án |
| `src/discovery_tracking.js`, `src/discovery_tracking.py` | Theo dõi truy vấn và nhật ký thay đổi trong SQLite |
| `src/discovery_releases.js`, `src/discovery_releases.py` | Đọc release GitHub, theo dõi thay đổi và đối chiếu với lần thử đã lưu |
| `src/discovery_review.js`, `src/discovery_review.py` | Liệt kê kết quả cần đối chiếu, mở kế hoạch đã lưu hoặc tạo bản nháp thử lại |
| `tests/` | Kiểm tra tự động |

Server kiểm tra Host/Origin local; không phục vụ file workspace hoặc key.
HTML escape dữ liệu repo và JSON nhúng; nội dung tài liệu không được thực thi.

## 10. Kiểm tra và xử lý lỗi

```bash
python3 -m unittest discover -s tests -q
```

Dùng `python scripts/test_offline.py` để chạy kiểm thử Python với kết nối mạng ngoài bị chặn. Kiểm thử dùng dữ liệu giả lập và thư mục tạm. Xem [hướng dẫn kiểm thử](../README.md#-chạy-kiểm-thử-tự-động) để chạy thêm các kiểm thử JavaScript bằng Node.js. Tình trạng dịch vụ trực tuyến cần được kiểm tra riêng.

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
