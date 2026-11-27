"""Explicit local-only UI test server. Does not call an external DB/model."""
from pathlib import Path
import sys
import uvicorn
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from integration_api import create_app
from integration_service import IntegrationService
from mateat.config import Settings
from tests.test_integration import recipes,Model

root=Path(__file__).resolve().parents[3]/'tmp'/'mateat-integrated-ui-check'
settings=Settings(state_db=root/'state.db',review_registry_path=root/'reviews.db',trace_path=root/'trace.jsonl',api_token='mateat-integration-test-only-token')
service=IntegrationService(settings,loader=recipes,model=Model())
uvicorn.run(create_app(settings,service=service),host='127.0.0.1',port=8038,access_log=False)
