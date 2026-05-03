from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import json
import os
import re
import csv
from io import StringIO
from fastapi.responses import StreamingResponse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = FastAPI(title="AI Blog Autowriter MVP")
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

TONES = {
    "professional": "전문적이고 신뢰감 있는",
    "friendly": "친근하고 쉽게 읽히는",
    "expert": "분석적이고 권위 있는",
    "sales": "전환 중심의 설득력 있는",
    "trendy": "가볍고 트렌디한",
}

class GenerateRequest(BaseModel):
    keywords: List[str]
    tone: str = "professional"
    audience: str = "일반 사용자"
    content_goal: str = "정보 제공"
    length: str = "medium"
    include_seo: bool = True
    include_image_prompt: bool = True
    batch_count: int = 1
    schedule_date: Optional[str] = ""


def slugify(text: str) -> str:
    text = re.sub(r"[^0-9a-zA-Z가-힣\s-]", "", text)
    text = re.sub(r"\s+", "-", text.strip())
    return text.lower() or "post"


def build_outline(keyword: str):
    return [
        f"{keyword}가 중요한 이유",
        f"{keyword}를 시작하기 전에 알아야 할 핵심 포인트",
        f"{keyword} 실전 적용 방법",
        f"{keyword} 관련 자주 묻는 질문",
    ]


def build_paragraph(keyword: str, heading: str, tone_desc: str, audience: str, goal: str) -> str:
    return (
        f"{heading}에서는 {keyword}를 {audience}의 관점에서 풀어냅니다. "
        f"이 문단은 {tone_desc} 흐름을 유지하면서, 독자가 바로 이해하고 활용할 수 있도록 구성됩니다. "
        f"특히 이 글의 목적이 {goal}인 만큼, 정의·장점·활용 사례·주의점까지 균형 있게 담아 검색 유입과 체류 시간을 함께 노릴 수 있게 설계합니다."
    )


def generate_article(keyword: str, idx: int, payload: GenerateRequest):
    tone_desc = TONES.get(payload.tone, TONES["professional"])
    outline = build_outline(keyword)
    title = f"{keyword} 완벽 가이드: 검색 유입을 높이는 실전 전략 {idx}"
    meta = f"{keyword}의 개념, 활용법, SEO 포인트를 한 번에 정리한 실전형 블로그 글입니다."
    intro = (
        f"{keyword}에 관심 있는 독자를 위해 준비한 글입니다. 이 글은 {tone_desc} 문체로 작성되며, "
        f"{payload.audience}이 빠르게 핵심을 파악하고 실제 활용까지 이어질 수 있도록 구성했습니다."
    )
    sections = []
    for heading in outline:
        sections.append({
            "heading": heading,
            "body": build_paragraph(keyword, heading, tone_desc, payload.audience, payload.content_goal)
        })

    conclusion = (
        f"정리하면 {keyword}는 단순한 키워드 소비가 아니라, 독자의 문제를 해결하는 방식으로 접근할 때 더 높은 성과를 기대할 수 있습니다. "
        f"제목, 구조, 문체, CTA를 함께 최적화하면 자동 글쓰기 시스템에서도 품질과 확장성을 동시에 확보할 수 있습니다."
    )

    image_prompt = (
        f"Create a clean editorial blog hero image about '{keyword}', modern Korean marketing style, "
        f"soft lighting, laptop desk scene, SEO analytics dashboard, premium brand feeling, no text"
    ) if payload.include_image_prompt else ""

    return {
        "keyword": keyword,
        "slug": slugify(keyword),
        "title": title,
        "meta_description": meta if payload.include_seo else "",
        "outline": outline if payload.include_seo else [],
        "intro": intro,
        "sections": sections,
        "conclusion": conclusion,
        "image_prompt": image_prompt,
        "scheduled_at": payload.schedule_date or "미지정",
        "status": "예약대기" if payload.schedule_date else "초안완료",
        "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/generate")
def generate(payload: GenerateRequest):
    keywords = [k.strip() for k in payload.keywords if k.strip()]
    if not keywords:
        return JSONResponse(status_code=400, content={"error": "키워드를 1개 이상 입력해주세요."})

    articles = []
    expanded = []
    for keyword in keywords:
        for i in range(1, payload.batch_count + 1):
            expanded.append((keyword, i))

    for keyword, i in expanded:
        articles.append(generate_article(keyword, i, payload))

    dashboard = {
        "total_jobs": len(articles),
        "scheduled_jobs": sum(1 for a in articles if a["scheduled_at"] != "미지정"),
        "avg_sections": round(sum(len(a["sections"]) for a in articles) / len(articles), 1),
        "tones_used": sorted(list({payload.tone})),
    }
    return {"articles": articles, "dashboard": dashboard}


@app.post("/api/export/markdown")
def export_markdown(payload: GenerateRequest):
    keywords = [k.strip() for k in payload.keywords if k.strip()]
    if not keywords:
        return JSONResponse(status_code=400, content={"error": "키워드를 1개 이상 입력해주세요."})
    article = generate_article(keywords[0], 1, payload)
    parts = [f"# {article['title']}", "", article['intro'], ""]
    if article['meta_description']:
        parts += [f"> Meta Description: {article['meta_description']}", ""]
    for section in article['sections']:
        parts += [f"## {section['heading']}", section['body'], ""]
    parts += ["## 결론", article['conclusion'], ""]
    if article['image_prompt']:
        parts += ["## 이미지 프롬프트", article['image_prompt'], ""]
    markdown = "\n".join(parts)
    return StreamingResponse(iter([markdown.encode('utf-8')]), media_type="text/markdown", headers={"Content-Disposition": "attachment; filename=ai-blog-post.md"})


@app.post("/api/export/csv")
def export_csv(payload: GenerateRequest):
    keywords = [k.strip() for k in payload.keywords if k.strip()]
    if not keywords:
        return JSONResponse(status_code=400, content={"error": "키워드를 1개 이상 입력해주세요."})
    articles = [generate_article(keyword, 1, payload) for keyword in keywords]
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["keyword", "title", "meta_description", "scheduled_at", "status", "image_prompt"])
    for article in articles:
        writer.writerow([
            article["keyword"],
            article["title"],
            article["meta_description"],
            article["scheduled_at"],
            article["status"],
            article["image_prompt"],
        ])
    return StreamingResponse(iter([output.getvalue().encode('utf-8-sig')]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=ai-blog-posts.csv"})
