import anthropic
import os
from typing import List, Dict
import aiosqlite
from database import DB_PATH

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

# ===== CHẤM ĐIỂM PAPER BẰNG AI =====
async def score_paper(title: str, abstract: str) -> dict:
    """AI chấm điểm paper từ 1-10 và giải thích."""
    if not abstract or len(abstract.strip()) < 50:
        return {"score": 5, "reason": "Không đủ thông tin để đánh giá."}

    prompt = f"""Bạn là chuyên gia đánh giá paper khoa học. Hãy chấm điểm paper sau từ 1-10 dựa trên:
- Tính mới mẻ và đột phá (novelty)
- Tầm quan trọng và ứng dụng thực tế
- Độ rõ ràng của vấn đề giải quyết

Tiêu đề: {title}
Abstract: {abstract[:500]}

Trả lời ĐÚNG định dạng JSON sau (không thêm gì khác):
{{"score": <số từ 1-10>, "reason": "<giải thích ngắn 1-2 câu tiếng Việt>", "tags": ["<tag1>", "<tag2>"]}}"""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}]
        )
        import json
        text = message.content[0].text.strip()
        # Xử lý nếu có markdown code block
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        result = json.loads(text.strip())
        return result
    except Exception as e:
        print(f"❌ AI score error: {e}")
        return {"score": 5, "reason": "Không thể đánh giá lúc này.", "tags": []}


# ===== PHÁT HIỆN PAPER TRÙNG/GẦN GIỐNG =====
def similarity_score(title1: str, title2: str, abstract1: str, abstract2: str) -> float:
    """Tính độ tương đồng đơn giản giữa 2 paper dựa trên từ chung."""
    def get_words(text: str) -> set:
        import re
        words = re.findall(r'\b[a-z]{4,}\b', text.lower())
        # Loại stopwords phổ biến
        stopwords = {'that', 'this', 'with', 'from', 'have', 'which', 'they',
                     'been', 'were', 'also', 'more', 'than', 'show', 'using',
                     'based', 'such', 'these', 'their', 'both', 'each', 'into'}
        return set(words) - stopwords

    words1 = get_words(title1 + " " + abstract1[:300])
    words2 = get_words(title2 + " " + abstract2[:300])

    if not words1 or not words2:
        return 0.0

    intersection = words1 & words2
    union = words1 | words2
    return len(intersection) / len(union)  # Jaccard similarity


async def find_similar_papers(paper_id: int, user_id: int, threshold: float = 0.25) -> List[Dict]:
    """Tìm các paper tương đồng với paper đã cho."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        # Lấy paper gốc
        async with db.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)) as c:
            source = await c.fetchone()
        if not source:
            return []

        # Lấy tất cả paper của user
        async with db.execute("""
            SELECT p.* FROM papers p
            JOIN topics t ON p.topic_id = t.id
            WHERE t.user_id = ? AND p.id != ?
        """, (user_id, paper_id)) as c:
            all_papers = await c.fetchall()

        similar = []
        for paper in all_papers:
            score = similarity_score(
                source["title"], paper["title"],
                source["abstract"] or "", paper["abstract"] or ""
            )
            if score >= threshold:
                similar.append({
                    "id": paper["id"],
                    "title": paper["title"],
                    "authors": paper["authors"],
                    "published_date": paper["published_date"],
                    "url": paper["url"],
                    "similarity": round(score * 100, 1)
                })

        # Sắp xếp theo độ tương đồng giảm dần
        similar.sort(key=lambda x: x["similarity"], reverse=True)
        return similar[:5]


# ===== THÔNG BÁO TRONG APP =====
async def get_notifications(user_id: int) -> List[Dict]:
    """Lấy danh sách thông báo paper mới trong 24h."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT p.title, p.arxiv_id, p.url, p.created_at, t.name as topic_name
            FROM papers p
            JOIN topics t ON p.topic_id = t.id
            WHERE t.user_id = ?
            AND p.created_at >= datetime('now', '-24 hours')
            ORDER BY p.created_at DESC
            LIMIT 20
        """, (user_id,)) as c:
            rows = await c.fetchall()

    notifications = []
    for r in rows:
        notifications.append({
            "title": r["title"],
            "arxiv_id": r["arxiv_id"],
            "url": r["url"],
            "topic_name": r["topic_name"],
            "created_at": r["created_at"],
            "message": f"Paper mới trong chủ đề '{r['topic_name']}'"
        })
    return notifications
