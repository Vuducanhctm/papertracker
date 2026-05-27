from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
import aiosqlite
from database import DB_PATH
from arxiv_service import fetch_papers_from_arxiv
from ai_service import summarize_paper
import asyncio

scheduler = AsyncIOScheduler()

async def fetch_all_topics():
    """Lấy paper mới cho tất cả chủ đề của tất cả user."""
    print("🔄 Scheduler: Đang lấy paper mới từ arXiv...")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM topics") as cursor:
            topics = await cursor.fetchall()

        new_count = 0
        for topic in topics:
            papers = await fetch_papers_from_arxiv(topic["keywords"], max_results=5)

            for paper in papers:
                # Kiểm tra paper đã tồn tại chưa
                async with db.execute(
                    "SELECT id FROM papers WHERE arxiv_id = ?", (paper["arxiv_id"],)
                ) as cursor:
                    existing = await cursor.fetchone()

                if not existing:
                    # Tóm tắt paper bằng AI
                    summary = await summarize_paper(paper["title"], paper["abstract"])

                    await db.execute(
                        """INSERT INTO papers (arxiv_id, title, authors, abstract, summary,
                           published_date, url, topic_id)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            paper["arxiv_id"], paper["title"], paper["authors"],
                            paper["abstract"], summary, paper["published_date"],
                            paper["url"], topic["id"]
                        )
                    )
                    new_count += 1

        await db.commit()
        print(f"✅ Scheduler: Đã thêm {new_count} paper mới")

def start_scheduler():
    scheduler.add_job(
        fetch_all_topics,
        trigger=IntervalTrigger(hours=6),
        id="fetch_papers",
        replace_existing=True,
    )
    scheduler.start()
    print("⏰ Scheduler started - tự động lấy paper mỗi 6 giờ")

def stop_scheduler():
    scheduler.shutdown()
