import httpx
import xml.etree.ElementTree as ET
from typing import List, Dict
import re
import asyncio

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

async def fetch_papers_from_arxiv(keywords: str, max_results: int = 10) -> List[Dict]:
    """Lấy paper từ arXiv theo từ khóa."""
    keyword_list = [k.strip() for k in keywords.split(",") if k.strip()]
    # Dùng query đơn giản hơn để tránh bị chặn
    query = " ".join(keyword_list[:2])  # Chỉ dùng 2 từ khóa đầu

    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    # Thử tối đa 3 lần nếu bị rate limit
    for attempt in range(3):
        try:
            await asyncio.sleep(attempt * 3)  # Chờ lâu hơn mỗi lần thử lại
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(ARXIV_API, params=params)
                if response.status_code == 429:
                    print(f"⚠️ arXiv rate limit, chờ {(attempt+1)*5}s...")
                    await asyncio.sleep((attempt + 1) * 5)
                    continue
                response.raise_for_status()
                papers = parse_arxiv_response(response.text)
                print(f"✅ Lấy được {len(papers)} paper từ arXiv")
                return papers
        except httpx.RequestError as e:
            print(f"❌ arXiv request error (lần {attempt+1}): {e}")
            if attempt < 2:
                await asyncio.sleep(5)

    print("❌ Không thể lấy paper từ arXiv sau 3 lần thử")
    return []

def parse_arxiv_response(xml_text: str) -> List[Dict]:
    """Parse XML response từ arXiv."""
    papers = []
    try:
        root = ET.fromstring(xml_text)
        entries = root.findall("atom:entry", NS)

        for entry in entries:
            raw_id = entry.findtext("atom:id", default="", namespaces=NS)
            arxiv_id = raw_id.split("/abs/")[-1].strip()

            title = entry.findtext("atom:title", default="", namespaces=NS)
            title = re.sub(r"\s+", " ", title).strip()

            abstract = entry.findtext("atom:summary", default="", namespaces=NS)
            abstract = re.sub(r"\s+", " ", abstract).strip()

            published = entry.findtext("atom:published", default="", namespaces=NS)
            published_date = published[:10] if published else ""

            authors_elems = entry.findall("atom:author/atom:name", NS)
            authors = ", ".join([a.text for a in authors_elems if a.text])

            url = f"https://arxiv.org/abs/{arxiv_id}"

            if arxiv_id and title:
                papers.append({
                    "arxiv_id": arxiv_id,
                    "title": title,
                    "authors": authors,
                    "abstract": abstract,
                    "published_date": published_date,
                    "url": url,
                })
    except ET.ParseError as e:
        print(f"❌ XML parse error: {e}")

    return papers
