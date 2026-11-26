import argparse
import json
import secrets
import threading
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from answer_api import AnswerAPIError
from chat_service import ChatService, Conversation
from extract_recipe import build_drafts, check_drafts
from recipe_store import RecipeStoreError, recipe_count

FRONTEND = Path(__file__).resolve().parent / "frontend"
service = ChatService()
sessions = {}
session_lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def send(self, status, content, content_type="application/json; charset=utf-8", cookie=None):
        body = json.dumps(content, ensure_ascii=False).encode() if isinstance(content, dict) else content
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", f"mate_session={cookie}; HttpOnly; SameSite=Strict; Path=/")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in {"/health", "/healthz"}:
            self.send(200, {"ok": True})
            return
        if path == "/api/status":
            status, error = service.status, service.error
            try:
                count = recipe_count()
            except RecipeStoreError as store_error:
                count = 0
                if status == "ready":
                    status, error = "error", str(store_error)
            self.send(200, {"status": status, "error": error, "recipe_count": count})
            return
        files = {"/": ("index.html", "text/html"), "/styles.css": ("styles.css", "text/css"),
                 "/app.js": ("app.js", "text/javascript"), "/submit": ("submit.html", "text/html"),
                 "/submit.js": ("submit.js", "text/javascript")}
        if path not in files:
            self.send(404, {"error": "페이지를 찾을 수 없습니다."})
            return
        filename, mime = files[path]
        self.send(200, (FRONTEND / filename).read_bytes(), mime + "; charset=utf-8")

    def handle_submission(self, path):
        """팀원 레시피 제출 화면: 추출과 검사만 하고 DB에는 쓰지 않습니다."""
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1_000_000:
                raise ValueError("요청 크기가 올바르지 않습니다. 원문은 10만 자 이하로 올려 주세요.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("요청 형식이 올바르지 않습니다.")
            if path == "/api/check":
                records = data.get("records")
                if not isinstance(records, list) or not records:
                    raise ValueError("레시피 배열이 필요합니다.")
                self.send(200, check_drafts(records))
                return
            text, url = data.get("text"), data.get("url")
            if not isinstance(text, str) or not text.strip() or len(text) > 100_000:
                raise ValueError("원문을 1~100,000자로 올려 주세요.")
            if not isinstance(url, str) or not url.strip():
                raise ValueError("원문 URL을 입력해 주세요.")
            likes, comments = data.get("likes"), data.get("comments")
            for value in (likes, comments):
                if value is not None and (type(value) is not int or value < 0):
                    raise ValueError("공감·댓글 수는 0 이상의 정수여야 합니다.")
            optional = {k: (data.get(k) or "").strip() or None for k in ("author", "published_date")}
            records, notes = build_drafts(
                text, url, optional["author"], mate=data.get("mate") is True,
                published_date=optional["published_date"], likes=likes, comments=comments,
            )
            self.send(200, {"records": records, **notes})
        except (ValueError, UnicodeError, AttributeError) as error:
            self.send(400, {"error": str(error)})
        except (AnswerAPIError, RecipeStoreError) as error:
            self.send(502, {"error": str(error)})
        except Exception as error:
            print("Submission error:", repr(error), flush=True)
            self.send(500, {"error": "추출하지 못했어요. 잠시 후 다시 시도해 주세요."})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in {"/api/chat", "/api/reset", "/api/select", "/api/extract", "/api/check"}:
            self.send(404, {"error": "요청 경로를 찾을 수 없습니다."})
            return
        # 배포 환경은 HTTPS 프록시 뒤에 있으므로 스킴 대신 호스트가 같은지만 비교합니다.
        origin = self.headers.get("Origin")
        hosts = {self.headers.get("Host", ""), self.headers.get("X-Forwarded-Host", "")} - {""}
        if origin and urlsplit(origin).netloc not in hosts:
            self.send(403, {"error": "같은 화면에서 요청해 주세요."})
            return
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            self.send(415, {"error": "JSON 요청이 필요합니다."})
            return
        if path in {"/api/extract", "/api/check"}:
            self.handle_submission(path)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16000:
                raise ValueError("요청 크기가 올바르지 않습니다.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("요청 형식이 올바르지 않습니다.")
            if path == "/api/chat":
                question = data.get("question")
                if not isinstance(question, str) or not question.strip() or len(question) > 1200:
                    raise ValueError("1~1,200자 이내로 질문해 주세요.")
            if path == "/api/select":
                if not isinstance(data.get("choice_token"), str) or type(data.get("candidate")) is not int:
                    raise ValueError("선택 요청 형식이 올바르지 않습니다.")
        except (ValueError, UnicodeError) as error:
            self.send(400, {"error": str(error)})
            return
        if service.status != "ready" and path in {"/api/chat", "/api/select"}:
            self.send(503, {"error": "서버를 준비 중입니다." if service.status == "loading" else "API 또는 Supabase 설정이 없습니다. 환경 변수를 설정하고 서버를 다시 실행해 주세요."})
            return
        if not service.lock.acquire(blocking=False):
            self.send(409, {"error": "다른 질문에 답변 중입니다. 잠시 후 다시 보내주세요."})
            return
        try:
            cookies = SimpleCookie()
            try:
                cookies.load(self.headers.get("Cookie", ""))
            except Exception:
                cookies = SimpleCookie()
            token = cookies["mate_session"].value if "mate_session" in cookies else None
            with session_lock:
                now = time.monotonic()
                for key in list(sessions):
                    if now - sessions[key][1] > 7200:
                        del sessions[key]
                if token not in sessions:
                    if len(sessions) >= 128:
                        del sessions[min(sessions, key=lambda key: sessions[key][1])]
                    token = secrets.token_urlsafe(24)
                    sessions[token] = (Conversation(), now)
                conversation = sessions[token][0]
                sessions[token] = (conversation, now)
            if path == "/api/reset":
                sessions[token] = (Conversation(), now)
                response = {"ok": True}
            elif path == "/api/select":
                response = service.select(data["choice_token"], data["candidate"], conversation)
            else:
                response = service.reply(question.strip(), conversation)
            self.send(200, response, cookie=token)
        except (AnswerAPIError, RecipeStoreError) as error:
            self.send(502, {"error": str(error)})
        except ValueError as error:
            self.send(422, {"error": str(error)})
        except Exception as error:
            print("Chat error:", repr(error), flush=True)
            self.send(500, {"error": "답변을 만들지 못했어요. 잠시 후 다시 시도해 주세요."})
        finally:
            service.lock.release()


def run(host: str, port: int) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    service.initialize()
    print(f"Hi, Mate! http://{host}:{port}", flush=True)
    if service.error:
        print("설정 오류:", service.error, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    run("127.0.0.1", args.port)
