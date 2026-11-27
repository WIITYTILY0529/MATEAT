"""Non-content execution metadata. Failure to log never changes a committed turn."""
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
from threading import Lock
from .prompts import INTENT_PROMPT, ANSWER_PROMPT

PROMPT_VERSION = hashlib.sha256((INTENT_PROMPT+"\n"+ANSWER_PROMPT).encode()).hexdigest()[:16]


class TraceSink:
    def __init__(self, path: Path | None = None):
        self.path=path
        self.lock=Lock()

    def write(self, record: dict):
        # Callers construct an allow-listed record; no message/credentials/prompts.
        record={**record,"at":datetime.now(timezone.utc).isoformat()}
        logging.getLogger("mateat.requests").info("execution %s",json.dumps(record,ensure_ascii=False))
        if self.path is not None:
            try:
                with self.lock:
                    self.path.parent.mkdir(parents=True,exist_ok=True)
                    # Bounded single-process developer log, with one prior segment.
                    if self.path.exists() and self.path.stat().st_size>2_000_000:
                        self.path.replace(self.path.with_suffix(".previous.jsonl"))
                    with self.path.open("a",encoding="utf-8") as stream:
                        stream.write(json.dumps(record,ensure_ascii=False)+"\n")
            except OSError:
                logging.getLogger("mateat.requests").warning("Execution metadata could not be saved")
