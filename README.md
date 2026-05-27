# Paper Tracker - Hệ thống theo dõi paper khoa học

## Cấu trúc dự án
```
paper_tracker/
├── backend/
│   ├── main.py          # FastAPI app, định nghĩa tất cả API
│   ├── database.py      # Kết nối SQLite, tạo bảng
│   ├── models.py        # Pydantic models (schema dữ liệu)
│   ├── auth.py          # Đăng ký, đăng nhập, JWT
│   ├── arxiv_service.py # Lấy paper từ arXiv API
│   ├── ai_service.py    # Tóm tắt paper bằng Claude AI
│   └── scheduler.py     # Tự động lấy paper định kỳ
├── frontend/
│   ├── templates/
│   │   └── index.html   # Giao diện chính (SPA)
│   └── static/
│       ├── css/style.css
│       └── js/app.js    # Toàn bộ logic frontend
├── requirements.txt
└── README.md
```

## Cài đặt & Chạy

### 1. Cài thư viện
```bash
pip install -r requirements.txt
```

### 2. Tạo file .env
```
ANTHROPIC_API_KEY=your_api_key_here
SECRET_KEY=your_secret_key_here
```

### 3. Chạy server
```bash
cd backend
uvicorn main:app --reload --port 8000
```

### 4. Mở trình duyệt
Truy cập: http://localhost:8000

## Tài khoản demo
- Email: demo@example.com
- Password: demo123
