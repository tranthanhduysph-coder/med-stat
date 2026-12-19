# MED-STAT

Ứng dụng Flask hỗ trợ học NCKH và thống kê y học, tạo đề cương, trắc nghiệm, bài tập vận dụng và tư vấn SPSS bằng Gemini.

## Cài đặt

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Khai báo `GEMINI_API_KEY` trong `.env`, sau đó chạy:

```powershell
python app.py
```

Ứng dụng chạy tại `http://127.0.0.1:5000`.

## Test

```powershell
python -m unittest discover -s tests -v
```

## Cấu hình

- `GEMINI_API_KEY`: API key của Gemini.
- `GEMINI_MODEL`: model Gemini duy nhất, mặc định `gemini-3.5-flash-lite`. URL API được dựng tự động từ model này; không dùng `GEMINI_API_URL` cũ.
- `SECRET_KEY`: chuỗi bí mật cho Flask session, bắt buộc thay trong production.
- `FLASK_DEBUG`: `1` để bật debug mode, mặc định `0`.
- `PORT`: cổng chạy server, mặc định `5000`.
- `MAX_REQUEST_BYTES`: kích thước payload tối đa, mặc định `65536` byte.
- `MAX_QUERY_LENGTH`: độ dài câu hỏi tối đa, mặc định `4000` ký tự.
- `MAX_API_REQUESTS` và `API_WINDOW_SECONDS`: giới hạn số request AI theo cửa sổ thời gian và IP.
