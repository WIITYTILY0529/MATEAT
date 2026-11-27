"""Linux container CMD/health check, using no credentials or external services."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

# Exercise lazy initialization too: /healthz alone cannot catch missing packaged
# resources. This uses only a temporary DB and never calls a model or Supabase.
from integration_service import IntegrationService
from mateat.config import Settings

with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary)
    service=IntegrationService(Settings(state_db=root/'state.db',review_registry_path=root/'reviews.db'),loader=lambda: [])
    assert service.snapshot('container-fixture')['workspace']['version']==0

process=subprocess.Popen(['./entrypoint.sh'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
try:
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        if process.poll() is not None:
            raise RuntimeError('Container entry point exited before readiness')
        try:
            with urlopen('http://127.0.0.1:3000/healthz',timeout=1) as response:
                assert response.status==200 and json.load(response)=={'ok':True}
            print('Container entrypoint and health check passed')
            break
        except OSError:
            time.sleep(0.2)
    else:
        raise RuntimeError('Container health check did not become ready')
finally:
    process.terminate()
    try: process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill();process.communicate()
