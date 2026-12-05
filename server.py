"""블로그 콘텐츠 생성 API (파이썬 표준 라이브러리만 사용)"""
import html, json, os, re, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).parent
MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")

STYLES = [
    {"id": "info", "name": "정보 정리형", "keywords": ["방법", "정리", "기준", "신청", "자격", "가이드", "초보"],
     "title": "{t} 총정리: 처음이라면 이것부터", "outline": ["핵심 요약", "기본 개념", "단계별 방법", "주의사항", "자주 묻는 질문"]},
    {"id": "review", "name": "경험 후기형", "keywords": ["후기", "다녀", "써본", "사용", "방문", "맛집", "여행"],
     "title": "{t} 직접 해본 솔직 후기", "outline": ["시작한 이유", "실제 과정", "좋았던 점", "아쉬운 점", "추천 대상"]},
    {"id": "compare", "name": "비교 분석형", "keywords": ["비교", "추천", "차이", "vs", "가격", "선택", "장비"],
     "title": "{t} 비교: 나에게 맞는 선택은?", "outline": ["비교 기준", "항목별 비교표", "장단점", "상황별 추천", "결론"]},
    {"id": "list", "name": "리스트형", "keywords": ["가지", "top", "베스트", "모음", "꿀팁", "체크"],
     "title": "{t} 전에 알아둘 5가지", "outline": ["첫 번째", "두 번째", "세 번째", "네 번째", "다섯 번째", "마무리"]},
    {"id": "story", "name": "스토리텔링형", "keywords": ["이야기", "도전", "시작", "변화", "일상", "회고"],
     "title": "{t}, 그날 이후 달라진 것", "outline": ["상황", "문제", "시도", "변화", "배운 점"]},
]

# 실제 게시물이 아닌, 자주 쓰이는 구성을 보여주기 위한 창작 예시
SAMPLES = [
    {"style_id": "info", "title": "[예시] 전입신고 방법 총정리: 준비물부터 처리 확인까지", "description": "첫 문단에 결론 요약, 이후 단계별 소제목과 FAQ"},
    {"style_id": "review", "title": "[예시] 제주 루어낚시 입문 후기: 첫 출조에서 배운 점", "description": "시간 순서 구성, 직접 찍은 사진, 아쉬운 점까지 기록"},
    {"style_id": "compare", "title": "[예시] 무선 이어폰 비교: 출퇴근용과 운동용의 차이", "description": "비교 기준 제시 후 표와 상황별 추천"},
    {"style_id": "list", "title": "[예시] 자취 첫 달에 챙길 체크리스트 7가지", "description": "번호형 소제목, 항목마다 짧은 실행 팁"},
    {"style_id": "story", "title": "[예시] 반복되던 문의를 줄이기까지 바꾼 것들", "description": "문제 상황, 시도, 결과 순서의 이야기 구성"},
]

class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message); self.status = status

def call_json(url, headers, body=None):
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise ApiError(502, f"외부 API 오류 (HTTP {e.code}). 키와 이용 설정을 확인하세요.")
    except (OSError, ValueError):
        raise ApiError(502, "외부 API에 연결하지 못했습니다.")

def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s))

def examples(query):
    key_id, key = os.getenv("NCP_APIGW_API_KEY_ID"), os.getenv("NCP_APIGW_API_KEY")
    if not (query and key_id and key):
        return {"source": "sample", "items": SAMPLES}
    qs = urllib.parse.urlencode({"query": query, "display": 5, "sort": "sim", "format": "json"})
    res = call_json("https://naverapihub.apigw.ntruss.com/search/v1/blog?" + qs,
                    {"X-NCP-APIGW-API-KEY-ID": key_id, "X-NCP-APIGW-API-KEY": key})
    return {"source": "naver", "items": [
        {"title": clean(i["title"]), "description": clean(i["description"]), "link": i["link"]}
        for i in res.get("items", [])]}

def required_topic(d):
    topic, memo = str(d.get("topic", "")).strip(), str(d.get("memo", "")).strip()
    if not topic and not memo:
        raise ApiError(400, "주제나 핵심 메모를 입력하세요.")
    return (topic or memo.splitlines()[0])[:100], memo[:3000]

def recommend(d):
    topic, memo = required_topic(d)
    text = f"{topic} {memo}".lower()
    out = []
    for s in STYLES:
        hits = [k for k in s["keywords"] if k in text]
        out.append({"id": s["id"], "name": s["name"], "score": len(hits),
                    "reason": f"입력에 '{', '.join(hits)}' 표현이 있음" if hits else "기본 추천",
                    "title": s["title"].format(t=topic), "outline": s["outline"]})
    out.sort(key=lambda x: -x["score"])
    return {"recommendations": out[:3]}

def generate(d):
    topic, memo = required_topic(d)
    style = next((s for s in STYLES if s["id"] == d.get("style_id")), None)
    if not style:
        raise ApiError(400, "style_id가 올바르지 않습니다.")
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        body = "\n\n".join(f"## {h}\n[여기에 내용 작성]" for h in style["outline"])
        return {"mode": "template", "content": f"# {style['title'].format(t=topic)}\n\n메모: {memo or '-'}\n\n{body}"}
    system = ("한국어 블로그 글 작성자다. 제목, 도입, 소제목, 마무리, 해시태그를 갖춘 마크다운 초안을 쓴다. "
              "메모에 없는 경험, 후기, 수치, 가격은 지어내지 말고 [직접 입력] 또는 [확인 필요]로 표시한다. "
              "키워드를 억지로 반복하지 않는다.")
    prompt = f"주제: {topic}\n핵심 메모: {memo}\n스타일: {style['name']}\n구성: {', '.join(style['outline'])}"
    res = call_json("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                    {"model": MODEL, "max_tokens": 3000, "system": system,
                     "messages": [{"role": "user", "content": prompt}]})
    text = "".join(b.get("text", "") for b in res.get("content", []) if b.get("type") == "text")
    return {"mode": "ai", "content": text, "truncated": res.get("stop_reason") == "max_tokens"}

class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers(); self.wfile.write(raw)

    def run(self, fn):
        try:
            self.send(200, fn())
        except ApiError as e:
            self.send(e.status, {"error": str(e)})

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            self.send(200, (BASE / "index.html").read_bytes(), "text/html")
        elif u.path == "/api/examples":
            self.run(lambda: examples(urllib.parse.parse_qs(u.query).get("q", [""])[0][:100]))
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        fn = {"/api/recommend": recommend, "/api/generate": generate}.get(self.path)
        if not fn:
            return self.send(404, {"error": "not found"})
        # JSON 요청만 허용 (다른 사이트의 폼 전송으로 API 비용이 나가는 것 방지)
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self.send(415, {"error": "application/json만 지원합니다."})
        def work():
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n <= 20000: raise ValueError
                d = json.loads(self.rfile.read(n))
                if not isinstance(d, dict): raise ValueError
            except ValueError:
                raise ApiError(400, "요청 본문이 올바르지 않습니다.")
            return fn(d)
        self.run(work)

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
