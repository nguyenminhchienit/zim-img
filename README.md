# ZIM AI Book Cover Generator

Tạo bìa sách từ PDF đọc thử, chỉnh sửa và xuất PNG. Mặc định AI chạy trên máy, không cần khóa API.

## 1. Cài lần đầu trên Windows

Cài [Python 3.13 (64-bit)](https://www.python.org/downloads/windows/), [Git](https://git-scm.com/download/win) và [Ollama](https://ollama.com/download/windows). Khi cài Python, chọn **Add Python to PATH** nếu có.

Mở Ollama, sau đó mở PowerShell. Chạy `python --version` để kiểm tra máy đang dùng Python 3.12 hoặc 3.13.

**Tải mã nguồn** bằng hai lệnh sau. Nếu đã tải ZIP, giải nén và mở PowerShell trong thư mục chứa `requirements.txt`, rồi bỏ qua hai lệnh này.

```powershell
git clone https://github.com/nguyenminhchienit/zim-img.git
cd zim-img
```

Chạy lần lượt từng dòng để **cài thư viện và tải mô hình AI**. Cần Internet để tải khoảng 3 GB mô hình.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
ollama pull qwen3-vl:2b-instruct
.\.venv\Scripts\python.exe download_model.py
```

## 2. Mở ứng dụng mỗi lần sử dụng

Mở Ollama. Trong thư mục dự án, mở PowerShell và chạy lệnh sau.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Mở **[http://127.0.0.1:8000](http://127.0.0.1:8000)** trong trình duyệt. Giữ PowerShell mở khi dùng. Nhấn `Ctrl+C` để dừng.

## 3. Chuyển dự án cũ sang máy mới (nếu cần)

Git chỉ tải mã nguồn. Để giữ sách, logo, phông chữ và lịch sử tạo bìa, dừng ứng dụng trên cả hai máy rồi chép toàn bộ thư mục `data` từ máy cũ vào thư mục dự án trên máy mới, cạnh `app`. Nếu máy mới đã có dữ liệu, hãy sao lưu trước khi thay thế.

[Xem hướng dẫn tạo bìa và cấu hình nâng cao](docs/huong-dan.md)
