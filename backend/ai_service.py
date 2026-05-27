import anthropic
import os

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

async def summarize_paper(title: str, abstract: str) -> str:
    """Tóm tắt paper bằng Claude AI, trả về tiếng Việt."""
    if not abstract or len(abstract.strip()) < 50:
        return "Không có đủ thông tin để tóm tắt."

    prompt = f"""Bạn là trợ lý nghiên cứu khoa học. Hãy tóm tắt paper sau bằng tiếng Việt, ngắn gọn trong 3-4 câu. 
Tập trung vào: vấn đề giải quyết, phương pháp chính, kết quả nổi bật.

Tiêu đề: {title}

Abstract: {abstract}

Tóm tắt:"""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}]
        )
        return message.content[0].text.strip()
    except Exception as e:
        print(f"❌ AI summarize error: {e}")
        return "Không thể tóm tắt lúc này. Vui lòng thử lại sau."


async def suggest_related_keywords(topics: list) -> list:
    """Gợi ý từ khóa liên quan dựa trên chủ đề đang theo dõi."""
    if not topics:
        return []

    topic_names = ", ".join([t["name"] for t in topics])
    prompt = f"""Người dùng đang theo dõi các chủ đề: {topic_names}.
Gợi ý 5 từ khóa tìm kiếm liên quan ngắn gọn (tiếng Anh), mỗi từ khóa trên một dòng, không đánh số."""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=150,
            messages=[{"role": "user", "content": prompt}]
        )
        suggestions = message.content[0].text.strip().split("\n")
        return [s.strip() for s in suggestions if s.strip()][:5]
    except Exception as e:
        print(f"❌ AI suggest error: {e}")
        return []
