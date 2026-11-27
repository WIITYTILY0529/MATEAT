"""Linux container CMD/health check, using no credentials or external services."""
import json
import subprocess
import time
from urllib.request import urlopen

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
