#!/bin/bash
# Finder에서 더블클릭해 로컬 MATEat 서버를 실행합니다.
set -e
cd "$(dirname "$0")"

if [[ -x .venv/bin/python ]]; then
  python_bin=.venv/bin/python
elif [[ -x ../venv1/bin/python ]]; then
  python_bin=../venv1/bin/python
else
  python_bin=python3
fi

exec "$python_bin" -B -u - <<'PY'
import errno
import os

try:
    from dotenv import load_dotenv
except ImportError:
    raise SystemExit("이 Python에 python-dotenv를 설치한 뒤 다시 실행해 주세요.") from None

load_dotenv(".env", interpolate=False)
os.environ.setdefault("ANSWER_API_BASE_URL", "https://api.upstage.ai/v1")
os.environ.setdefault("ANSWER_API_MODEL", "solar-mini4")
if not os.environ.get("ANSWER_API_KEY") and os.environ.get("UPSTAGE_API_KEY"):
    os.environ["ANSWER_API_KEY"] = os.environ["UPSTAGE_API_KEY"]

required = ("SUPABASE_URL", "SUPABASE_KEY", "ANSWER_API_KEY")
missing = [name for name in required if not os.environ.get(name, "").strip()]
if missing:
    raise SystemExit(".env 설정을 확인해 주세요. 누락된 변수: " + ", ".join(missing))

try:
    port = int(os.environ.get("PORT", "3000"))
    if not 1 <= port <= 65535:
        raise ValueError
except ValueError:
    raise SystemExit("PORT에는 1~65535 사이의 정수를 지정해 주세요.") from None

from mateat.server import run

try:
    run("127.0.0.1", port)
except OSError as error:
    if error.errno != errno.EADDRINUSE:
        raise
    raise SystemExit(f"포트 {port}가 사용 중입니다. 이미 켜 둔 서버는 http://127.0.0.1:{port}/ 에서 확인하세요.") from None
PY
