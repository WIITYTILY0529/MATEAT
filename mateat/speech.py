"""사용자 스터디: 아이폰에서 손 없이 쓰기 위한 음성 중계.

아이폰 브라우저는 음성 인식·브라우저 음성을 쓰면 마이크가 끊기므로, 화면은 마이크 녹음과 음성 파일 재생만 하고
글자 변환(Groq Whisper)과 음성 합성(Google Cloud TTS)은 서버가 외부 서비스에 넘깁니다.
키는 환경 변수 GROQ_API_KEY, GOOGLE_TTS_API_KEY에서만 읽고 응답·로그에 남기지 않습니다.
"""
import base64
import json
import logging
import os
import threading
from collections import OrderedDict
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .errors import AgentError, ConfigError, InputError

log = logging.getLogger("mateat")
GROQ_MODEL = "whisper-large-v3-turbo"
VOICES = {"ko": ("ko-KR", "ko-KR-Wavenet-A"), "en": ("en-US", "en-US-Wavenet-F")}
MAX_AUDIO = 1_000_000   # 16kHz 모노 WAV로 약 30초
MAX_TEXT = 600
AGENT = "MATEat-study/1.0"  # 파이썬 기본 표시(Python-urllib)는 일부 서비스 앞단에서 봇으로 막힙니다.
_cache, _lock = OrderedDict(), threading.Lock()  # 같은 문장을 다시 만들지 않습니다(메모리 512MB 안에서 200개까지).


def _reason(error, key):
    """외부 서비스 오류 문구 앞부분(키는 가립니다). 원인을 알 수 있게 오류에 붙입니다."""
    try:
        text = error.read()[:150].decode("utf-8", "replace")
    except OSError:
        return ""
    return " ".join(text.replace(key, "***").split())


def _key(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name}을 설정해 주세요.")
    return value


def transcribe(wav: bytes, lang: str) -> str:
    """WAV 한 구간을 글자로 바꿉니다."""
    if not 0 < len(wav) <= MAX_AUDIO or wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise InputError("음성 파일을 확인해 주세요.")
    key = _key("GROQ_API_KEY")
    base = os.environ.get("GROQ_API_BASE", "https://api.groq.com/openai/v1").rstrip("/")
    boundary = "mateatstt"
    fields = {"model": GROQ_MODEL, "language": "en" if lang == "en" else "ko", "response_format": "json", "temperature": "0"}
    body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode() for k, v in fields.items())
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"speech.wav\"\r\n"
             "Content-Type: audio/wav\r\n\r\n").encode() + wav + f"\r\n--{boundary}--\r\n".encode()
    request = Request(f"{base}/audio/transcriptions", data=body, method="POST",
                      headers={"Authorization": f"Bearer {key}", "User-Agent": AGENT,
                               "Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urlopen(request, timeout=20) as response:
            text = json.load(response).get("text")
    except HTTPError as error:
        reason = _reason(error, key)
        log.warning("음성 인식 실패 HTTP %s: %s", error.code, reason)
        raise AgentError(f"음성 인식에 실패했어요 (HTTP {error.code}). {reason}".strip()) from None
    except (URLError, OSError, ValueError, AttributeError):
        raise AgentError("음성 인식 서비스에 연결하지 못했어요.") from None
    return text.strip() if isinstance(text, str) else ""


def synthesize(text: str, lang: str) -> bytes:
    """문장을 MP3로 바꿉니다."""
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise InputError(f"읽을 문장은 {MAX_TEXT}자까지예요.")
    text = text.strip()
    code, name = VOICES["en" if lang == "en" else "ko"]
    with _lock:
        if (name, text) in _cache:
            _cache.move_to_end((name, text))
            return _cache[(name, text)]
    key = _key("GOOGLE_TTS_API_KEY")
    url = os.environ.get("GOOGLE_TTS_URL", "https://texttospeech.googleapis.com/v1/text:synthesize")
    payload = {"input": {"text": text}, "voice": {"languageCode": code, "name": name},
               "audioConfig": {"audioEncoding": "MP3", "speakingRate": 1.0}}
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode(), method="POST",
                      headers={"Content-Type": "application/json", "X-Goog-Api-Key": key, "User-Agent": AGENT})
    try:
        with urlopen(request, timeout=20) as response:
            audio = base64.b64decode(json.load(response)["audioContent"])
    except HTTPError as error:
        reason = _reason(error, key)
        log.warning("음성 합성 실패 HTTP %s: %s", error.code, reason)
        raise AgentError(f"음성 합성에 실패했어요 (HTTP {error.code}). {reason}".strip()) from None
    except (URLError, OSError, ValueError, KeyError, TypeError):
        raise AgentError("음성 합성 서비스에 연결하지 못했어요.") from None
    with _lock:
        _cache[(name, text)] = audio
        while len(_cache) > 200:
            _cache.popitem(last=False)
    return audio
