# 현재 웹 앱 실행 안내

웹 진입점은 `app.py` → `integrated_server.py` → `integration_api.py`다. 버튼·대화·조리·저장은 공통 서버 상태를 사용한다.

현재 학교 배포와 통합 브랜치를 구분한다. 통합 구현·검증 범위와 학교 배포 전 저장공간/모델 접근 확인은 [통합 현황](docs/INTEGRATION_STATUS.md), 실행 설정은 [README](README.md)를 따른다.

로컬 검사에는 격리된 테스트 DB와 합성 모델만 사용했다. 실제 학교 계정·Supabase·모델·재배포 보존이 확인되기 전 운영 준비 완료로 표시하지 않는다.
