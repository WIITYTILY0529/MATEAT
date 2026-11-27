"""VibeHub 배포용 진입점. 컨테이너 안에서 모든 주소(0.0.0.0)의 PORT로 서버를 엽니다."""
import os

from integrated_server import run

if __name__ == "__main__":
    run("0.0.0.0", int(os.environ.get("PORT", "3000")))
