import json, os, threading
from pathlib import Path

DATA = Path(os.getenv("ALFRED_DATA_DIR") or Path(__file__).with_name("data"))
DATA.mkdir(parents=True, exist_ok=True)
_lock = threading.RLock()


def read(name, default):
    with _lock:
        p = DATA / name
        if not p.exists():
            return default
        try:
            return json.loads(p.read_text("utf-8"))
        except Exception:
            return default


def write(name, obj):
    with _lock:
        (DATA / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False), "utf-8")


def update(name, default, fn):
    with _lock:
        p = DATA / name
        try:
            obj = json.loads(p.read_text("utf-8")) if p.exists() else default
        except Exception:
            obj = default
        result = fn(obj)
        p.write_text(json.dumps(obj, indent=2, ensure_ascii=False), "utf-8")
        return result
