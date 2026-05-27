from fastapi import FastAPI, Depends, HTTPException, status, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import aiosqlite
from typing import Optional, List
from dotenv import load_dotenv
import os

load_dotenv()

from database import get_db, init_db
from models import *
from auth import hash_password, verify_password, create_access_token, get_current_user
from arxiv_service import fetch_papers_from_arxiv
from ai_service import summarize_paper, suggest_related_keywords
from scheduler import start_scheduler, stop_scheduler, fetch_all_topics

# ===== LIFESPAN =====
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    start_scheduler()
    yield
    stop_scheduler()

# ===== APP =====
app = FastAPI(
    title="Paper Tracker API",
    description="Hệ thống theo dõi và tóm tắt paper khoa học từ arXiv",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files & templates
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Trên Render, PORT được set tự động
PORT = int(os.environ.get("PORT", 8000))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "frontend/static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "frontend/templates"))

# ===========================
# ROUTE: Trang chủ
# ===========================
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# ===========================
# AUTH ENDPOINTS
# ===========================
@app.post("/api/auth/register", response_model=Token)
async def register(data: UserRegister, db: aiosqlite.Connection = Depends(get_db)):
    async with db.execute("SELECT id FROM users WHERE email = ?", (data.email,)) as cursor:
        if await cursor.fetchone():
            raise HTTPException(status_code=400, detail="Email đã được sử dụng")

    hashed = hash_password(data.password)
    async with db.execute(
        "INSERT INTO users (email, hashed_password, full_name) VALUES (?, ?, ?)",
        (data.email, hashed, data.full_name)
    ) as cursor:
        user_id = cursor.lastrowid
    await db.commit()

    token = create_access_token({"sub": str(user_id)})
    return Token(access_token=token)


@app.post("/api/auth/login", response_model=Token)
async def login(data: UserLogin, db: aiosqlite.Connection = Depends(get_db)):
    async with db.execute("SELECT * FROM users WHERE email = ?", (data.email,)) as cursor:
        user = await cursor.fetchone()

    if not user or not verify_password(data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")

    token = create_access_token({"sub": str(user["id"])})
    return Token(access_token=token)


@app.get("/api/auth/me", response_model=UserOut)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserOut(
        id=current_user["id"],
        email=current_user["email"],
        full_name=current_user.get("full_name"),
        created_at=str(current_user["created_at"]),
    )

# ===========================
# TOPICS ENDPOINTS
# ===========================
@app.get("/api/topics", response_model=List[TopicOut])
async def get_topics(
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT * FROM topics WHERE user_id = ? ORDER BY created_at DESC",
        (current_user["id"],)
    ) as cursor:
        rows = await cursor.fetchall()
    return [TopicOut(**dict(r)) for r in rows]


@app.post("/api/topics", response_model=TopicOut)
async def create_topic(
    data: TopicCreate,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    async with db.execute(
        "INSERT INTO topics (user_id, name, keywords) VALUES (?, ?, ?)",
        (current_user["id"], data.name, data.keywords)
    ) as cursor:
        topic_id = cursor.lastrowid
    await db.commit()

    async with db.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)) as cursor:
        topic = await cursor.fetchone()

    # Lấy paper ngay lập tức khi tạo chủ đề mới
    papers = await fetch_papers_from_arxiv(data.keywords, max_results=10)
    for paper in papers:
        async with db.execute("SELECT id FROM papers WHERE arxiv_id = ?", (paper["arxiv_id"],)) as c:
            if not await c.fetchone():
                summary = await summarize_paper(paper["title"], paper["abstract"])
                await db.execute(
                    """INSERT INTO papers (arxiv_id, title, authors, abstract, summary,
                       published_date, url, topic_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (paper["arxiv_id"], paper["title"], paper["authors"],
                     paper["abstract"], summary, paper["published_date"],
                     paper["url"], topic_id)
                )
    await db.commit()

    return TopicOut(**dict(topic))


@app.put("/api/topics/{topic_id}", response_model=TopicOut)
async def update_topic(
    topic_id: int,
    data: TopicUpdate,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT * FROM topics WHERE id = ? AND user_id = ?",
        (topic_id, current_user["id"])
    ) as cursor:
        topic = await cursor.fetchone()
    if not topic:
        raise HTTPException(status_code=404, detail="Chủ đề không tồn tại")

    new_name = data.name or topic["name"]
    new_keywords = data.keywords or topic["keywords"]
    await db.execute(
        "UPDATE topics SET name = ?, keywords = ? WHERE id = ?",
        (new_name, new_keywords, topic_id)
    )
    await db.commit()

    async with db.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)) as cursor:
        updated = await cursor.fetchone()
    return TopicOut(**dict(updated))


@app.delete("/api/topics/{topic_id}", response_model=MessageResponse)
async def delete_topic(
    topic_id: int,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT id FROM topics WHERE id = ? AND user_id = ?",
        (topic_id, current_user["id"])
    ) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="Chủ đề không tồn tại")

    await db.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
    await db.commit()
    return MessageResponse(message="Đã xóa chủ đề thành công")

# ===========================
# PAPERS ENDPOINTS
# ===========================
@app.get("/api/papers", response_model=List[PaperOut])
async def get_papers(
    topic_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    user_id = current_user["id"]
    offset = (page - 1) * limit

    # Chỉ lấy paper của các topic thuộc user này
    base_query = """
        SELECT p.*, 
               CASE WHEN f.id IS NOT NULL THEN 1 ELSE 0 END as is_favorite
        FROM papers p
        JOIN topics t ON p.topic_id = t.id
        LEFT JOIN favorites f ON f.paper_id = p.id AND f.user_id = ?
        WHERE t.user_id = ?
    """
    params = [user_id, user_id]

    if topic_id:
        base_query += " AND p.topic_id = ?"
        params.append(topic_id)

    if keyword:
        base_query += " AND (p.title LIKE ? OR p.abstract LIKE ? OR p.authors LIKE ?)"
        kw = f"%{keyword}%"
        params.extend([kw, kw, kw])

    base_query += " ORDER BY p.published_date DESC, p.created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    async with db.execute(base_query, params) as cursor:
        rows = await cursor.fetchall()

    return [PaperOut(**{k: v for k, v in dict(r).items() if k != "is_favorite"}, is_favorite=bool(r["is_favorite"])) for r in rows]


@app.get("/api/papers/{paper_id}", response_model=PaperOut)
async def get_paper_detail(
    paper_id: int,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    user_id = current_user["id"]
    query = """
        SELECT p.*,
               CASE WHEN f.id IS NOT NULL THEN 1 ELSE 0 END as is_favorite
        FROM papers p
        JOIN topics t ON p.topic_id = t.id
        LEFT JOIN favorites f ON f.paper_id = p.id AND f.user_id = ?
        WHERE p.id = ? AND t.user_id = ?
    """
    async with db.execute(query, (user_id, paper_id, user_id)) as cursor:
        row = await cursor.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Paper không tồn tại")

    return PaperOut(**{k: v for k, v in dict(row).items() if k != "is_favorite"}, is_favorite=bool(row["is_favorite"]))


@app.post("/api/papers/fetch", response_model=MessageResponse)
async def manual_fetch(
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Kích hoạt lấy paper thủ công."""
    await fetch_all_topics()
    return MessageResponse(message="Đã cập nhật paper mới thành công!")

# ===========================
# FAVORITES ENDPOINTS
# ===========================
@app.post("/api/favorites/toggle", response_model=MessageResponse)
async def toggle_favorite(
    data: FavoriteToggle,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    user_id = current_user["id"]
    paper_id = data.paper_id

    async with db.execute(
        "SELECT id FROM favorites WHERE user_id = ? AND paper_id = ?",
        (user_id, paper_id)
    ) as cursor:
        existing = await cursor.fetchone()

    if existing:
        await db.execute(
            "DELETE FROM favorites WHERE user_id = ? AND paper_id = ?",
            (user_id, paper_id)
        )
        msg = "Đã bỏ khỏi danh sách yêu thích"
    else:
        await db.execute(
            "INSERT INTO favorites (user_id, paper_id) VALUES (?, ?)",
            (user_id, paper_id)
        )
        msg = "Đã thêm vào danh sách yêu thích"

    await db.commit()
    return MessageResponse(message=msg)


@app.get("/api/favorites", response_model=List[PaperOut])
async def get_favorites(
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    user_id = current_user["id"]
    query = """
        SELECT p.*, 1 as is_favorite
        FROM papers p
        JOIN favorites f ON f.paper_id = p.id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC
    """
    async with db.execute(query, (user_id,)) as cursor:
        rows = await cursor.fetchall()
    return [PaperOut(**{k: v for k, v in dict(r).items() if k != "is_favorite"}, is_favorite=True) for r in rows]

# ===========================
# NÂNG CAO: GỢI Ý
# ===========================
@app.get("/api/suggestions")
async def get_suggestions(
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Gợi ý từ khóa dựa trên chủ đề đang theo dõi (AI-powered)."""
    async with db.execute(
        "SELECT * FROM topics WHERE user_id = ?", (current_user["id"],)
    ) as cursor:
        topics = [dict(r) for r in await cursor.fetchall()]

    suggestions = await suggest_related_keywords(topics)
    return {"suggestions": suggestions}


@app.get("/api/stats")
async def get_stats(
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Thống kê tổng quan cho user."""
    user_id = current_user["id"]

    async with db.execute(
        "SELECT COUNT(*) as cnt FROM topics WHERE user_id = ?", (user_id,)
    ) as c:
        topic_count = (await c.fetchone())["cnt"]

    async with db.execute(
        "SELECT COUNT(*) as cnt FROM papers p JOIN topics t ON p.topic_id = t.id WHERE t.user_id = ?",
        (user_id,)
    ) as c:
        paper_count = (await c.fetchone())["cnt"]

    async with db.execute(
        "SELECT COUNT(*) as cnt FROM favorites WHERE user_id = ?", (user_id,)
    ) as c:
        fav_count = (await c.fetchone())["cnt"]

    async with db.execute(
        """SELECT t.name, COUNT(p.id) as count
           FROM topics t LEFT JOIN papers p ON p.topic_id = t.id
           WHERE t.user_id = ? GROUP BY t.id ORDER BY count DESC""",
        (user_id,)
    ) as c:
        by_topic = [dict(r) for r in await c.fetchall()]

    return {
        "total_topics": topic_count,
        "total_papers": paper_count,
        "total_favorites": fav_count,
        "papers_by_topic": by_topic,
    }


# ===========================
# NÂNG CAO: THÔNG BÁO
# ===========================
@app.get("/api/notifications")
async def get_notifications(
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    from advanced_features import get_notifications
    notifications = await get_notifications(current_user["id"])
    return {"notifications": notifications, "count": len(notifications)}


# ===========================
# NÂNG CAO: PHÁT HIỆN TRÙNG
# ===========================
@app.get("/api/papers/{paper_id}/similar")
async def get_similar_papers(
    paper_id: int,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    from advanced_features import find_similar_papers
    similar = await find_similar_papers(paper_id, current_user["id"])
    return {"similar_papers": similar}


# ===========================
# NÂNG CAO: CHẤM ĐIỂM AI
# ===========================
@app.get("/api/papers/{paper_id}/score")
async def get_paper_score(
    paper_id: int,
    current_user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    query = """
        SELECT p.* FROM papers p
        JOIN topics t ON p.topic_id = t.id
        WHERE p.id = ? AND t.user_id = ?
    """
    async with db.execute(query, (paper_id, current_user["id"])) as cursor:
        paper = await cursor.fetchone()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper không tồn tại")

    from advanced_features import score_paper
    result = await score_paper(paper["title"], paper["abstract"] or "")
    return result
