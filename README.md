# ZIM AI Book Cover Generator

Ứng dụng tiếng Việt để quản lý dự án sách, tài liệu tham khảo, cấu hình thương hiệu và phiên bản bìa. Chạy trên một máy, sử dụng một tiến trình FastAPI và một cơ sở dữ liệu SQLite. Giao diện HTML, CSS, JavaScript thuần và Fabric.js được phục vụ trực tiếp từ máy chủ.

## Cài đặt trên Windows

Dùng Python 3.12. Mở PowerShell tại thư mục dự án và chạy lần lượt các lệnh sau.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Trước khi khởi động lần đầu, có thể đặt `SEED_EXAMPLES=false` trong `.env` để tạo thư viện trống. Mặc định có 6 dự án mẫu với bìa minh họa dạng ảnh phẳng. Nút **Ẩn dự án mẫu** chỉ thay đổi cách hiển thị trên trình duyệt. Cấu hình thương hiệu ban đầu luôn trống. Biểu tượng ứng dụng, màu giao diện, khổ làm việc ban đầu 800 × 1200 px và các bìa mẫu đều độc lập với nhận diện sách của ZIM.

## Chạy ứng dụng

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Mở [ứng dụng](http://127.0.0.1:8000/) hoặc [tài liệu API](http://127.0.0.1:8000/docs). Giữ cửa sổ PowerShell mở trong khi sử dụng. Nhấn Ctrl+C để dừng. Lần sau chỉ cần chạy lại lệnh trên. Nếu đã cài các gói trực tiếp trong Python hiện hành, có thể dùng `python` thay cho `.\.venv\Scripts\python.exe`.

Ứng dụng dành cho máy cá nhân tin cậy. Phiên bản này chưa có đăng nhập và phân quyền. Chỉ mở trên localhost.

## Quy trình cho biên tập viên

1. Chọn **Tạo dự án**, nhập tên sách, tác giả và mô tả. Có thể chọn một PDF đọc thử và nhiều bìa tham chiếu ngay lúc tạo hoặc thêm sau ở trang chi tiết.
2. Tại **Dự án sách**, tìm theo tên hoặc tác giả, lọc theo trạng thái, sắp xếp, chọn dạng lưới hoặc danh sách. Dùng ngôi sao để đánh dấu yêu thích và nút ba chấm để sửa thông tin, cập nhật trạng thái hoặc lưu trữ. Có thể khôi phục từ **Đã lưu trữ**.
3. Tại **Thương hiệu**, thêm tài nguyên và quy tắc được duyệt. Vùng bố cục dùng tọa độ phần trăm tính từ góc trên bên trái. Chọn **Lưu phiên bản** để áp dụng. Để khôi phục, chọn **Phiên bản**, mở một bản cũ rồi lưu thành bản mới. Nếu hai cửa sổ cùng sửa bản cũ, máy chủ sẽ báo xung đột.
4. Mở một dự án và chọn **Thiết kế bìa**. Nhấp đúp để sửa chữ, kéo góc để đổi kích thước, chọn ảnh tham chiếu hoặc logo để chèn. Chọn ô màu để áp dụng cho chữ đang chọn hoặc nền. Bật vùng bố cục để căn chỉnh. Các đường hướng dẫn được loại khỏi ảnh xuất.
5. **Kiểm tra bìa** rà soát đối tượng vượt mép, bìa trống, tỷ lệ, phông và màu chữ hoặc nền theo cấu hình hiện hành. Quy tắc văn bản, bố cục và nội dung hình ảnh cần được kiểm tra thủ công. **Lưu bìa** tạo một bản chỉnh sửa được trong lịch sử. **PNG** chỉ tải ảnh về máy. Đây là bản thiết kế bìa trước, chưa có chế bản in, gáy hay bìa sau.
6. Trong **Lịch sử tạo bìa**, mở một bản cũ hoặc dùng lại ảnh AI. Khi sửa lại, trình soạn thảo áp dụng cấu hình thương hiệu hiện hành. Bản ghi cũ vẫn giữ số phiên bản thương hiệu lúc lưu.

## Tệp và dữ liệu

| Loại | Định dạng | Giới hạn mỗi tệp |
| --- | --- | --- |
| PDF đọc thử | PDF không mã hóa, có ít nhất một trang | 40 MiB |
| Logo và bìa tham chiếu | PNG, JPEG, WebP tĩnh | 12 MiB, 25 megapixel |
| Phông chữ | TTF, OTF, WOFF, WOFF2 | 8 MiB |

PyMuPDF kiểm tra PDF, đếm trang và trích xuất lớp văn bản. Bản scan chưa có lớp chữ cần OCR trước. Khi một tệp lỗi trong lúc tạo dự án, các tệp hợp lệ và dự án vẫn được giữ. Có thể tải lại tệp lỗi từ trang chi tiết.

- `DATA_DIR` mặc định là `data/` tương đối với thư mục dự án. Giữ nguyên đường dẫn này giữa các lần khởi động. Nếu thay đổi, hãy đặt ngoài thư mục giao diện và loại thư mục dữ liệu khỏi Git.
- `studio.sqlite3` lưu dự án, metadata tệp, toàn bộ cấu hình thương hiệu dưới dạng JSON theo phiên bản, liên kết tới logo và phông, nhật ký, nội dung lớp bìa và liên kết ảnh xem trước.
- `files/` giữ dữ liệu nhị phân theo mã riêng. Các tệp đã thay, gỡ khỏi danh sách hoặc tải lên nhưng chưa lưu cấu hình có thể vẫn nằm trên đĩa. Không xóa thủ công vì các phiên bản trước có thể tham chiếu đến chúng.
- Sao lưu bằng cách dừng máy chủ và sao chép toàn bộ thư mục dữ liệu. Khi phục hồi, trỏ `DATA_DIR` đến bản sao và khởi động lại.

## Phân tích sách bằng mô hình miễn phí trên máy

Cài [Ollama](https://ollama.com/download), mở ứng dụng rồi chạy lệnh sau một lần. [Qwen3-VL 2B Instruct](https://ollama.com/library/qwen3-vl:2b-instruct) dùng giấy phép Apache 2.0, dung lượng tải khoảng 1,9 GB. Có thể chạy bằng CPU. Mỗi lần phân tích có thể mất vài phút.

```powershell
ollama pull qwen3-vl:2b-instruct
```

Trong **Dự án sách**, mở dự án và chọn **Phân tích sách**. Nếu chưa có PDF, có thể nhấn **Dùng PDF đọc thử của ZIM** để tải bản demo công khai về máy. Thao tác này cần Internet và không thay thế PDF có sẵn. Bốn thẻ hỗ trợ quy trình sau.

1. **Nội dung sách**. Mở PDF để kiểm tra thứ tự trang trong tệp. Nhập số trang, ví dụ `3, 6-8`. Trang 1 luôn bị chặn tại máy chủ. Tự bỏ qua các trang bìa khác kể cả bìa sau. Trích xuất, đọc lại và đánh dấu xác nhận trước khi phân tích. Mô hình chỉ nhận số trang và văn bản được chọn. Mỗi lần tối đa 60 trang và 9.000 ký tự. Có thể thử với trang 3 và 6 của [bản đọc thử từ ZIM](https://zim.vn/sach/understanding-vocab-for-ielts-2nd-edition).
2. **Bìa tham chiếu**. Tích chọn từ 1 đến 6 ảnh trong dự án, xác nhận quyền sử dụng. Ảnh được thu nhỏ, gửi theo thứ tự tới Ollama trên máy. Không chọn bìa gốc của sách làm tham chiếu. Đối chiếu bằng chứng, xác nhận hoặc từ chối từng đề xuất. Độ tin cậy do mô hình ước lượng. Duyệt quy luật chỉ ảnh hưởng dự án hiện tại. Cấu hình thương hiệu chung vẫn do người dùng quản lý.
3. **Concept bìa**. Sau khi phân tích nội dung, tạo tối đa ba đề xuất dựa trên kết quả, phiên bản thương hiệu và quy luật đã duyệt. Chọn một concept để xem chỉ dẫn trong trình sửa. Nếu thay PDF, tập trang, kết quả nội dung, cấu hình hoặc quy luật đã duyệt, cần lập lại concept. Thao tác chọn không tự gọi dịch vụ tạo ảnh.
4. **Nhật ký**. Mở từng bản ghi để xem model, prompt nguyên văn, phản hồi, thời gian, token đầu vào và đầu ra nếu Ollama trả về. Các lần lỗi vẫn được ghi lại. Nội dung đã trích và prompt có thể chứa văn bản sách. Giữ kín thư mục dữ liệu và bản sao lưu.

Phân tích, nhận diện và đề xuất concept dùng `http://127.0.0.1:11434/api/chat` và không cần API key. Có thể đặt `OLLAMA_TEXT_MODEL` và `OLLAMA_VISION_MODEL` trong `.env` cho model cục bộ tương thích JSON Schema. Model thị giác phải hỗ trợ ảnh. Tải model bằng Ollama trước khi đổi cấu hình, sau đó khởi động lại FastAPI. Mặc định dùng chung Qwen3-VL cho cả hai. Không tự chuyển sang dịch vụ trả phí khi có lỗi.

## Tạo ảnh AI tùy chọn

Các chức năng cục bộ hoạt động khi để trống `OPENAI_API_KEY`. Để bật **Ảnh AI**, đặt khóa trong `.env` và khởi động lại. `OPENAI_IMAGE_MODEL` mặc định là `gpt-image-1`. Tích hợp dùng OpenAI Images API với đầu ra base64, kích thước 1024 × 1536. Việc gọi mô hình phụ thuộc quyền tài khoản, mạng và có thể phát sinh phí.

Đối với OpenAI, máy chủ chỉ gửi mô tả nhập tại hộp thoại AI cùng chỉ dẫn tạo tranh nền. PDF, ảnh tham chiếu, logo và cấu hình thương hiệu không được tự động gửi đến OpenAI. Mô tả, thời điểm, kết quả hoặc lỗi được lưu cục bộ. Không nhập thông tin bí mật vào mô tả. Không đưa `.env` vào Git.

## Cấu trúc và kiểm thử

`app/main.py` lắp ghép các router. `app/db.py` khởi tạo schema, quản lý giao dịch. Các module trong `app/modules/` chạy chung một ứng dụng.

| Tệp | Trách nhiệm |
| --- | --- |
| projects.py | Dự án, trạng thái, yêu thích và lưu trữ |
| brand.py | Kiểm tra cấu hình, tạo và đọc các phiên bản thương hiệu |
| documents.py | Kiểm tra, lưu và đọc tệp cục bộ |
| analysis.py | Điều phối phân tích nội dung, nhận diện, xét duyệt và lựa chọn concept |
| inference.py | Pydantic JSON Schema, gọi Ollama cục bộ và ghi nhật ký từng lần chạy |
| generation.py | Gọi dịch vụ tạo ảnh theo yêu cầu |
| editor.py | Lưu lớp thiết kế và PNG xem trước |
| quality.py | Xác thực cấu trúc bìa và cảnh báo |
| logs.py | Lịch sử toàn hệ thống và từng dự án |

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Thư mục `.pytest-studio-tmp/` dành riêng cho pytest và được làm sạch khi chạy lại. Bộ kiểm thử sử dụng cơ sở dữ liệu độc lập và mô phỏng dịch vụ AI. Thư viện trình duyệt được đóng gói trong `app/static/vendor/` kèm giấy phép của Fabric.js 6.7.1, Lucide 0.468.0 và Inter từ Fontsource 5.2.5. Không cần Node.js để chạy ứng dụng.
