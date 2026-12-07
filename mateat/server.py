"""로컬 데모 HTTP 서버."""
import json
import logging
import os
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .answer_api import AnswerAPIError
from .recipe_store import RecipeStoreError

from .agent import chat_result, more_search_results
from .cards import add_time_displays, home, recipe_card, summary
from .catalog import ASSETS_DIR, get_recipe, has_recipe, recipe_catalog
from .diet import validate_profile
from .errors import AgentError, ConfigError, InputError
from .fridge import (compare_recipe_to_fridge, completion_ingredients, edit_stock, stock_details, stock_name,
                     suggest_used, use_stock)
from .onboarding import KEY as ONBOARDING_KEY, pending_setup, restriction_choices, save_setup
from .preferences import CUISINES, validate_preferences
from .session import sessions
from . import speech, chat_store
from .browse import browse
from .translate import answer_to_english, to_korean, translate_texts
from . import user_store
from .user_store import UserStoreError

log = logging.getLogger("mateat")

ASSETS = {"/": ("index.html", "text/html; charset=utf-8"), "/app.css": ("app.css", "text/css; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/i18n.js": ("i18n.js", "text/javascript; charset=utf-8"), "/logo.png": ("logo.png", "image/png"),
          "/logo_ivory.png": ("logo_ivory.png", "image/png")}
SWATCHES, PATTERNS = 8, ("solid", "stripes", "dots", "stars")
SPEECH_CALLS = 300  # 세션 하나가 외부 음성 서비스(인식·합성)를 부를 수 있는 횟수(무료 사용량 보호)
CHAT_STREAM = "application/x-ndjson"



class DemoHandler(BaseHTTPRequestHandler):
    COOKIE = "mateat_sid"
    REFRESH = "mateat_login"  # 서버가 재시작돼도 로그인을 이어 가는 refresh 토큰

    def session(self):
        if getattr(self, "_session", None):
            return self._session
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except CookieError:
            pass
        sid = jar[self.COOKIE].value if self.COOKIE in jar else None
        sid, session, created = sessions.get(sid)
        self._new_sid = sid if created else None
        self._session = session
        if session.auth is None and self.REFRESH in jar and jar[self.REFRESH].value:
            try:
                session.switch_user(user_store.refresh(jar[self.REFRESH].value))
            except UserStoreError:
                session.switch_user(None)  # 만료된 쿠키는 지웁니다.
        else:
            session.load()
        return session

    def cookie_headers(self):
        # VibeHub 포털은 앱을 iframe으로 띄웁니다. HTTPS에서는 iframe 안에서도 쿠키가 남도록 SameSite=None을 씁니다.
        proto = self.headers.get("X-Forwarded-Proto", "")
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        secure = proto == "https" or (not proto and host not in ("127.0.0.1", "localhost", "[::1]"))
        attrs = "; Path=/; HttpOnly; " + ("Secure; SameSite=None; Partitioned" if secure else "SameSite=Lax")
        headers = []
        if getattr(self, "_new_sid", None):
            headers.append(f"{self.COOKIE}={self._new_sid}{attrs}")
        session = getattr(self, "_session", None)
        if session and session.auth_changed:
            session.auth_changed = False
            if session.auth:
                headers.append(f"{self.REFRESH}={session.auth['refresh']}{attrs}; Max-Age=2592000")
            else:
                headers.append(f"{self.REFRESH}={attrs}; Max-Age=0")
        return headers

    def respond(self, status, body, content_type="application/json; charset=utf-8"):
        if isinstance(body, bytes):
            payload = body
        else:
            payload = json.dumps(body, ensure_ascii=False).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            for header in self.cookie_headers():
                self.send_header("Set-Cookie", header)
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            # 응답 전에 상대가 연결을 끊었습니다. 보낼 곳이 없으니 한 줄만 남깁니다.
            self.close_connection = True
            print(f"응답 전 연결 끊김: {self.command} {urlsplit(self.path).path}", flush=True)

    def start_chat_stream(self):
        self.session()  # 응답을 열기 전에 기존 방식으로 세션 쿠키를 확보합니다.
        self.send_response(200)
        self.send_header("Content-Type", CHAT_STREAM + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-transform")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        for header in self.cookie_headers():
            self.send_header("Set-Cookie", header)
        self.end_headers()
        self._chat_connected = True

    def write_chat_event(self, event):
        if self._chat_connected:
            try:
                self.wfile.write((json.dumps(event, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                self._chat_connected = False

    def chat_progress(self, stage):
        self.write_chat_event({"event": "progress", "stage": stage})

    def finish_chat_stream(self, status, body):
        self.write_chat_event({"event": "response", "status": status, "body": body})

    def account(self, session):
        profile = {key: value for key, value in session.user_profile.items() if key != ONBOARDING_KEY}
        user = {**session.profile, "profile": profile, "cuisines": session.preferences,
                "onboarding": pending_setup(session), "demo": session.demo} if session.profile else None
        return {"user": user, "items": session.fridge_items(),
                "design": session.design, "layout": session.layout, "cuisines": CUISINES,
                "language": session.language, "favorite_ids": sorted(session.favorites),
                "speech": bool(os.environ.get("GROQ_API_KEY", "").strip() and os.environ.get("GOOGLE_TTS_API_KEY", "").strip())}

    def do_GET(self):
        self._session = None
        url = urlsplit(self.path)
        if url.path in ("/health", "/healthz"):
            return self.respond(200, {"ok": True})
        if url.path in ("/screen-review", "/screen-review/"):
            review = ASSETS_DIR / "screen-review.html"
            if not review.is_file():
                return self.respond(404, {"error": "Screen review was not built."})
            return self.respond(200, review.read_bytes(), "text/html; charset=utf-8")
        if url.path in ASSETS:
            if url.path == "/" and "new" in parse_qs(url.query):
                # /?new=1: 기존 세션(대화 기록·제외 재료·냉장고)을 버리고 새 세션으로 시작합니다.
                self._new_sid = sessions.get(None)[0]
            name, kind = ASSETS[url.path]
            return self.respond(200, (ASSETS_DIR / name).read_bytes(), kind)
        try:
            if url.path == "/api/chats":
                offset = parse_qs(url.query).get("offset", ["0"])[0]
                if not offset.isdigit():
                    raise UserStoreError("목록 위치를 확인해 주세요.", 400)
                return self.respond(200, chat_store.list_threads(self.session(), int(offset)))
            if url.path == "/api/chats/thread":
                query = parse_qs(url.query)
                before = query.get("before", [None])[0]
                if before is not None and not before.isdigit():
                    raise UserStoreError("메시지 위치를 확인해 주세요.", 400)
                return self.respond(200, chat_store.get_thread(self.session(), query.get("id", [""])[0], int(before) if before else None))
            if url.path == "/api/me":
                return self.respond(200, self.account(self.session()))
            if url.path == "/api/browse":
                params={k:v[0] for k,v in parse_qs(url.query).items()}
                with recipe_catalog(home=True):
                    return self.respond(200,browse(self.session(),params))
            if url.path == "/api/home":
                session = self.session()
                with recipe_catalog(home=True):
                    return self.respond(200, {"recipes": home(session)})
            if url.path == "/api/history":
                session = self.book_session()
                # 요리한 레시피만 읽습니다. 전체 원본을 읽으면 요청 한 번에 메모리를 180MB쯤 씁니다.
                cooked = [row["recipe_id"] for row in session.recipes.values() if row["cook_count"]]
                with recipe_catalog(recipe_ids=cooked):
                    return self.respond(200, {"recipes": self.history(session)})
            if url.path == "/api/book":
                session = self.book_session()
                with recipe_catalog(home=True):
                    return self.respond(200, {"recipes": self.book(session)})
            if url.path == "/api/cuisines":
                return self.respond(200, {"cuisines": CUISINES, "preferences": self.session().preferences})
            if url.path == "/api/fridge":
                session = self.session()
                with session.fridge_lock:
                    items = session.fridge_items()
                    if parse_qs(url.query).get("purchase") == ["1"]:
                        return self.respond(200, {"items": items, "revision": session.fridge_revision})
                return self.respond(200, items)
            if url.path == "/api/shopping/products":
                try:
                    catalog = json.loads(os.environ.get("SHOPPING_PRODUCTS_JSON", "[]"))
                except ValueError:
                    catalog = []
                fields = ("ingredient", "name", "capacity", "price", "image", "url")
                products = [row for row in catalog[:100] if isinstance(row, dict)
                            and all(isinstance(row.get(key), str) and row[key].strip() for key in fields)
                            and all(row[key].startswith("https://") for key in ("image", "url"))] if isinstance(catalog, list) else []
                return self.respond(200, {"products": [{key: row[key] for key in fields} for row in products]})
            if url.path in ("/api/recipe", "/api/fridge/complete"):
                recipe_id = parse_qs(url.query).get("id", [""])[0]
                with recipe_catalog(recipe_id=recipe_id):
                    if has_recipe(recipe_id):
                        session = self.session()
                        recipe = get_recipe(recipe_id)
                        with session.fridge_lock:
                            if url.path == "/api/fridge/complete":
                                rows = completion_ingredients(recipe, session.fridge)
                                for row in rows:
                                    row["stock"] = [{**item, "suggest": suggest_used(
                                        recipe, item["name"], session.fridge[item["name"]])} for item in row["stock"]]
                                result = {
                                    "revision": session.fridge_revision,
                                    "ingredients": rows,
                                    "logged_in": session.signed_in,
                                    "book": session.recipes.get(recipe_id),
                                }
                            else:
                                result = {"card": recipe_card(recipe_id, session, use_fridge=True),
                                          "recipe": recipe, "comparison": compare_recipe_to_fridge(
                                    recipe_id, fridge=session.fridge)}
                        return self.respond(200, result)
        except InputError as error:
            return self.respond(400, {"error": str(error)})
        except RecipeStoreError as error:
            return self.respond(502, {"error": str(error)})
        except UserStoreError as error:
            return self.respond(error.status, {"error": str(error)})
        self.respond(404, {"error": "요청한 자료를 찾을 수 없습니다."})

    def do_POST(self):
        self._session = None
        if self.path not in ("/api/chat", "/api/chat/search-more", "/api/fridge/complete", "/api/fridge", "/api/fridge/confirm",
                             "/api/login", "/api/signup", "/api/logout", "/api/demo", "/api/preferences", "/api/cuisines", "/api/book",
                             "/api/profile", "/api/fridge/design", "/api/fridge/layout", "/api/translate",
                             "/api/language", "/api/onboarding", "/api/stt", "/api/tts"):
            return self.respond(404, {"error": "없는 경로입니다."})
        origin = self.headers.get("Origin")
        hosts = {self.headers.get("Host", ""), self.headers.get("X-Forwarded-Host", "")} - {""}
        if origin and urlsplit(origin).netloc not in hosts:
            return self.respond(403, {"error": "같은 화면에서 요청해 주세요."})
        if self.path == "/api/stt":
            return self.speech_to_text()
        if self.headers.get_content_type() != "application/json":
            return self.respond(415, {"error": "JSON 요청이 필요합니다."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 65536:
                return self.respond(413 if size > 65536 else 400, {"error": "요청 크기를 확인해 주세요."})
            data = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeDecodeError):
            return self.respond(400, {"error": "요청 JSON을 읽을 수 없습니다."})
        english = self.headers.get("X-Lang") == "en"
        reply, progress = self.respond, None
        chat_ticket = None
        def save_chat_error(error):
            if chat_ticket:
                try:
                    chat_store.finish(self.session(), chat_ticket, error=error)
                except UserStoreError:
                    log.warning("채팅 오류 상태 저장 실패")
        try:
            accepts = {entry.split(";", 1)[0].strip() for entry in self.headers.get("Accept", "").split(",")}
            if self.path == "/api/chat" and CHAT_STREAM in accepts:
                self.start_chat_stream()
                reply, progress = self.finish_chat_stream, self.chat_progress
                progress("understand")
            if self.path == "/api/translate":
                session = self.session()
                scope = data.get("scope") if isinstance(data, dict) else None
                recipe_id = None
                if scope == "recipe_content":
                    recipe_id = data.get("recipe_id")
                    if not isinstance(recipe_id, str) or not 0 < len(recipe_id) <= 150:
                        raise InputError("레시피를 다시 선택해 주세요.")
                titles_only = scope == "browse_titles"
                # 범위 없는 번역도 이미 메모리에 있는 홈 레시피 목록으로 확인합니다.
                # 전체 원본을 읽으면 요청 한 번에 40초, 메모리 180MB쯤 듭니다. 조리 단계는 recipe_content로 옵니다.
                with recipe_catalog(home=recipe_id is None, recipe_id=recipe_id):
                    return self.respond(200, translate_texts(
                        data.get("texts") if isinstance(data, dict) else None, session, titles_only=titles_only))
            if self.path == "/api/language":
                language = data.get("language") if isinstance(data, dict) else None
                if language not in ("ko", "en"):
                    raise InputError("언어를 확인해 주세요.")
                self.session().save_language(language)
                return self.respond(200, {"language": language})
            if self.path == "/api/tts":
                self.count_speech()
                return self.respond(200, speech.synthesize(data.get("text") if isinstance(data, dict) else None,
                                                           "en" if english else "ko"), "audio/mpeg")
            if self.path in ("/api/chat", "/api/fridge/confirm") and isinstance(data, dict):
                data.pop("_conversation_context", None)
                chat_ticket = chat_store.begin(self.session(), data)
                if chat_ticket and chat_ticket.get("cached"):
                    payload = chat_ticket["payload"]
                    if payload.get("err"):
                        return reply(502, {"error": payload["err"]})
                    cached = payload["res"]
                    if self.path == "/api/fridge/confirm":
                        cached = {**cached, "items": self.session().fridge_items(), "layout": self.session().layout}
                    return reply(200, cached)
            if english and isinstance(data, dict):
                self.read_english(data)
            if self.path in ("/api/login", "/api/signup", "/api/logout", "/api/demo", "/api/preferences"):
                return self.respond(200, self.account_change(data))
            if self.path == "/api/profile":
                return self.respond(200, self.save_profile(data))
            if self.path == "/api/onboarding":
                session = self.session()
                save_setup(session, data)
                return self.respond(200, self.account(session))
            if self.path == "/api/fridge/design":
                return self.respond(200, self.save_design(data))
            if self.path == "/api/fridge/layout":
                return self.respond(200, self.save_layout(data))
            if self.path == "/api/book":
                with recipe_catalog(home=True):
                    return self.respond(200, {"recipes": self.mark_recipe(data)})
            if self.path == "/api/cuisines":
                scores = validate_preferences(data.get("preferences") if isinstance(data, dict) else None)
                self.session().save_preferences(scores)
                return self.respond(200, {"cuisines": CUISINES, "preferences": scores})
            if self.path == "/api/fridge/complete":
                recipe_id = data.get("recipe_id") if isinstance(data, dict) else None
                if not isinstance(recipe_id, str) or not recipe_id.strip() or len(recipe_id) > 500:
                    raise InputError("레시피를 찾을 수 없습니다.")
                with recipe_catalog(recipe_id=recipe_id):
                    return self.complete_cooking(data)
            if self.path == "/api/fridge/confirm":
                if not isinstance(data, dict):
                    raise InputError("냉장고 변경 확인 요청을 다시 확인해 주세요.")
                resolved = self.session().resolve_fridge_changes(data.get("confirmation_id"), data.get("decision"))
                chat_store.finish(self.session(), chat_ticket, result={"answer": resolved["answer"], "cards": [], "results": []})
                return self.respond(200, resolved)
            if self.path == "/api/fridge":
                session = self.session()
                with session.fridge_lock:
                    purchase = isinstance(data, dict) and data.get("action") == "purchase"
                    if purchase:
                        request_id, revision = data.get("request_id"), data.get("revision")
                        if not isinstance(request_id, str) or len(request_id) != 36 or type(revision) is not int:
                            raise InputError("구매 완료 요청을 다시 확인해 주세요.")
                        if request_id in session.purchase_receipts:
                            return self.respond(200, {"items": session.fridge_items()})
                        if revision != session.fridge_revision:
                            return self.respond(409, {"error": "냉장고가 변경됐어요. 이미 추가됐는지 확인한 뒤 다시 진행해 주세요."})
                    updated = edit_stock(session.fridge, data)
                    details = stock_details(data) if data["action"] == "save" else {}
                    changes = {stock_name(session.fridge, data["name"].strip()): details} if details else {}
                    if updated != session.fridge or changes:
                        session.commit_fridge(updated, details=changes)
                    if purchase:
                        session.purchase_receipts[request_id] = True
                        if len(session.purchase_receipts) > 128:
                            del session.purchase_receipts[next(iter(session.purchase_receipts))]
                    items = session.fridge_items()
                return self.respond(200, {"items": items})
            with recipe_catalog(chat=True):
                if self.path == "/api/chat/search-more":
                    return self.respond(200, more_search_results(data, self.session()))
                result = chat_result(data, self.session(), on_progress=progress)
                if english:
                    if progress and result["answer"]:
                        progress("answer")
                    result["answer"] = answer_to_english(result["answer"])
                chat_store.finish(self.session(), chat_ticket, result=result)
                reply(200, result)
        except UserStoreError as error:
            save_chat_error(error)
            reply(error.status, {"error": str(error)})
        except InputError as error:
            save_chat_error(error)
            reply(400, {"error": str(error)})
        except ConfigError as error:
            save_chat_error(error)
            reply(503, {"error": str(error)})
        except AgentError as error:
            save_chat_error(error)
            reply(502, {"error": str(error)})
        except (AnswerAPIError, RecipeStoreError) as error:
            save_chat_error(error)
            reply(502, {"error": str(error)})
        except Exception:
            save_chat_error("응답 처리 중 오류가 발생했어요.")
            log.exception("요청 처리 중 예기치 않은 오류")
            reply(500, {"error": "서버 내부 오류가 발생했습니다."})


    def read_english(self, data):
        """영어로 적은 질문과 재료 이름을 한국어로 바꿔, 검색과 알레르기 판단이 한국어 입력과 똑같이 동작하게 합니다."""
        if self.path == "/api/chat" and isinstance(data.get("request"), str):
            data["request"] = to_korean(data["request"])
        if self.path == "/api/fridge" and data.get("action") == "save" and isinstance(data.get("name"), str) \
                and len(data["name"]) <= 100 and data["name"].strip() not in self.session().fridge:
            data["name"] = to_korean(data["name"].strip(), "food")
        if self.path == "/api/profile":
            for owner, key in ((data.get("profile"), "allergy"), (data, "preferred_foods"), (data, "disliked_ingredients")):
                items = owner.get(key) if isinstance(owner, dict) else None
                if isinstance(items, list) and len(items) <= 20:
                    owner[key] = [to_korean(item.strip(), "allergy" if key == "allergy" else "food") if isinstance(item, str) and len(item) <= 30 else item
                                  for item in items]

    def book_session(self):
        session = self.session()
        if not session.signed_in:
            raise UserStoreError("요리 노트는 로그인한 뒤 쓸 수 있어요.", 401)
        return session

    def book(self, session):
        """즐겨찾기와 저장한 레시피. 카탈로그에서 없어진 레시피는 뺍니다."""
        return add_time_displays([{**row, **summary(get_recipe(row["recipe_id"]), session.diet),
                                  "fridge": compare_recipe_to_fridge(row["recipe_id"], fridge=session.fridge)}
                for row in session.recipes.values()
                if (row["favorite"] or row["saved_at"]) and has_recipe(row["recipe_id"])])

    def history(self, session):
        """요리한 레시피를 최근 순으로."""
        rows = [row for row in session.recipes.values() if row["cook_count"] and has_recipe(row["recipe_id"])]
        rows.sort(key=lambda row: row["last_cooked_at"], reverse=True)
        return add_time_displays([{**row, **summary(get_recipe(row["recipe_id"]), session.diet)} for row in rows])

    def count_speech(self):
        session = self.session()
        if session.speech_calls >= SPEECH_CALLS:
            raise InputError("음성 요청을 너무 많이 했어요. 잠시 후 다시 시도해 주세요.")
        session.speech_calls += 1

    def speech_to_text(self):
        """보이스 메이트의 불러서 말하기: 화면이 녹음한 말소리 구간(WAV)을 글자로 바꿉니다."""
        try:
            if self.headers.get_content_type() != "audio/wav":
                return self.respond(415, {"error": "WAV 음성이 필요합니다."})
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= speech.MAX_AUDIO:
                return self.respond(413 if size > speech.MAX_AUDIO else 400, {"error": "요청 크기를 확인해 주세요."})
            audio = self.rfile.read(size)
            self.count_speech()
            return self.respond(200, {"text": speech.transcribe(audio, "en" if self.headers.get("X-Lang") == "en" else "ko")})
        except ValueError:
            return self.respond(400, {"error": "요청 크기를 확인해 주세요."})
        except InputError as error:
            return self.respond(400, {"error": str(error)})
        except ConfigError as error:
            return self.respond(503, {"error": str(error)})
        except AgentError as error:
            return self.respond(502, {"error": str(error)})

    def save_profile(self, data):
        if not isinstance(data, dict):
            raise InputError("요청 형식을 확인해 주세요.")
        session = self.session()
        if not session.signed_in:
            raise UserStoreError("로그인한 뒤 저장할 수 있어요.", 401)
        submitted = data.get("profile")
        profile = {**session.user_profile, **validate_profile(submitted)}
        if "available_ingredients" in submitted:
            profile["available_ingredients"] = user_store.preference_list(submitted["available_ingredients"], "보유 재료")
        if "custom_diet" in submitted:
            profile["custom_diet"] = user_store.preference_list(submitted["custom_diet"], "직접 추가한 식단 제한")
        if "restriction_choices" in submitted:
            profile["restriction_choices"] = restriction_choices(submitted["restriction_choices"])
        session.save_profile(
            profile,
            user_store.preference_list(data.get("preferred_foods"), "좋아하는 음식"),
            user_store.preference_list(data.get("disliked_ingredients"), "싫어하는 재료"),
            validate_preferences(data.get("cuisines")))
        return self.account(session)

    def save_design(self, data):
        design = {"logo": data.get("logo") is not False} if isinstance(data, dict) else {}
        for part in ("ext", "int"):
            value = data.get(part) if isinstance(data, dict) else None
            if not isinstance(value, dict) or type(value.get("c")) is not int or not 0 <= value["c"] < SWATCHES \
                    or value.get("p") not in PATTERNS:
                raise InputError("냉장고 디자인을 확인해 주세요.")
            design[part] = {"c": value["c"], "p": value["p"]}
        session = self.session()
        session.save_design(design)
        return {"design": session.design}

    def save_layout(self, data):
        session = self.session()
        shelves = data.get("shelves") if isinstance(data, dict) else None
        if not isinstance(shelves, list) or len(shelves) != 4 or not all(
                isinstance(shelf, list) and all(isinstance(name, str) for name in shelf) for shelf in shelves):
            raise InputError("냉장고 배치를 확인해 주세요.")
        session.save_layout({name: (number, position) for number, shelf in enumerate(shelves)
                             for position, name in enumerate(shelf) if name in session.fridge})
        return {"layout": session.layout}

    def mark_recipe(self, data):
        recipe_id, action = (data.get("recipe_id"), data.get("action")) if isinstance(data, dict) else (None, None)
        session = self.book_session()
        if action not in ("favorite", "unfavorite", "remove") or not has_recipe(recipe_id) or (action != "favorite" and recipe_id not in session.recipes):
            raise InputError("요리 노트 변경 요청을 확인해 주세요.")
        session.mark_recipe(recipe_id, action)
        return self.book(session)

    def account_change(self, data):
        if not isinstance(data, dict):
            raise InputError("요청 형식을 확인해 주세요.")
        session = self.session()
        if self.path == "/api/login":
            session.switch_user(user_store.sign_in(data.get("username"), data.get("password")))
        elif self.path == "/api/signup":
            session.switch_user(user_store.sign_up(data.get("username"), data.get("password")))
        elif self.path == "/api/demo":
            session.start_demo()
        elif self.path == "/api/logout":
            if session.auth:
                user_store.sign_out(session.auth)
            session.switch_user(None)
        else:
            if not session.auth:
                raise UserStoreError("로그인한 뒤 저장할 수 있어요.", 401)
            user_store.rpc(session.token(), "set_preferences", {
                "p_preferred_foods": user_store.preference_list(data.get("preferred_foods"), "좋아하는 음식"),
                "p_disliked_ingredients": user_store.preference_list(data.get("disliked_ingredients"), "싫어하는 재료"),
            })
            session.load()
        return self.account(session)

    def complete_cooking(self, data):
        if not isinstance(data, dict):
            raise InputError("변경 요청 형식을 확인해 주세요.")
        recipe_id = data.get("recipe_id")
        names = data.get("used_up", [])
        used = data.get("used", {})
        revision = data.get("revision")
        if not has_recipe(recipe_id):
            raise InputError("레시피를 찾을 수 없습니다.")
        if type(revision) is not int or not isinstance(names, list) or not all(
            isinstance(name, str) and name for name in names
        ):
            raise InputError("재고 버전과 선택한 재료를 확인해 주세요.")
        if not isinstance(used, dict) or set(used) & set(names):
            raise InputError("사용한 재료를 확인해 주세요.")
        save, rating, note = data.get("save") is True, data.get("rating"), data.get("note") or None
        if rating is not None and (type(rating) is not int or not 1 <= rating <= 5):
            raise InputError("별점은 1~5점으로 입력해 주세요.")
        if note is not None and (not isinstance(note, str) or len(note) > 200):
            raise InputError("메모는 200자까지 입력할 수 있어요.")
        session = self.session()
        with session.fridge_lock:
            if revision != session.fridge_revision:
                status = 409
                result = {"error": "냉장고가 변경됐어요. 목록을 다시 불러와 확인해 주세요."}
            else:
                rows = completion_ingredients(get_recipe(recipe_id), session.fridge)
                allowed = {item["name"] for row in rows for item in row["stock"]}
                if not set(names) | set(used) <= allowed:
                    raise InputError("이 레시피와 연결된 냉장고 재료만 바꿀 수 있습니다.")
                updated = use_stock(session.fridge, used)
                for name in set(names):
                    del updated[name]
                ask = False
                if session.signed_in:
                    ask = session.complete_cooking(recipe_id, updated, save, rating, note)
                elif updated != session.fridge:
                    session.commit_fridge(updated)
                status = 200
                result = {"items": session.fridge_items(), "ask_favorite": ask,
                          "cook_count": session.recipes.get(recipe_id, {}).get("cook_count")}
        self.respond(status, result)


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description="MATEat 로컬 데모")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log-level", default="INFO")
    options = parser.parse_args(argv)
    logging.basicConfig(level=options.log_level.upper(), format="%(asctime)s %(levelname)s %(message)s")
    run("127.0.0.1", options.port)


def memory_line():
    """프로세스 RSS와 컨테이너(cgroup) 메모리 사용량/한도. 리눅스가 아니면 None입니다."""
    def read(path):
        try:
            with open(path) as file:
                return file.read()
        except OSError:
            return None
    status = read("/proc/self/status")
    if status is None:
        return None
    rss = next((line.split()[1] for line in status.splitlines() if line.startswith("VmRSS:")), "?")
    used, limit = read("/sys/fs/cgroup/memory.current"), read("/sys/fs/cgroup/memory.max")
    mb = lambda text: f"{int(text) // 2**20}MB" if text and text.strip().isdigit() else (text or "?").strip()
    return f"메모리: 프로세스 {int(rss) // 1024 if rss.isdigit() else '?'}MB, 컨테이너 {mb(used)} / 한도 {mb(limit)}, 스레드 {threading.active_count()}"


def log_memory(every=60):
    while True:
        line = memory_line()
        if line is None:
            return
        print(line, flush=True)
        time.sleep(every)


def warm_catalog():
    """서버가 켜지면 검색용 목록을 미리 읽어 둡니다. 첫 사용자가 20초씩 기다리지 않게 합니다."""
    from . import diet, recipe_store
    loaders = [recipe_store.list_recipe_titles, recipe_store.list_chat_summaries, diet.load_tags,
               recipe_store.browse_categories, recipe_store.list_home_recipes]
    started = time.monotonic()
    for load in loaders:
        try:
            load()
        except Exception as error:
            print(f"미리 읽기 실패: {load.__name__} ({type(error).__name__})", flush=True)
    print(f"검색 목록 미리 읽기 완료: {time.monotonic() - started:.1f}초", flush=True)


def run(host, port):
    threading.Thread(target=log_memory, daemon=True, name="memory-log").start()
    threading.Thread(target=warm_catalog, daemon=True, name="warm-catalog").start()
    with ThreadingHTTPServer((host, port), DemoHandler) as server:
        print(f"MATEat · http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
