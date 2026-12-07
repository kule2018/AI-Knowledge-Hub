import threading

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.alerting import evaluate_rules
from app.services.enterprise import flush_webhook_deliveries, scheduler_tick

_started = False
_thread: threading.Thread | None = None
_stop = threading.Event()


def _loop() -> None:
    while not _stop.wait(60):
        db = SessionLocal()
        try:
            scheduler_tick(db)
            evaluate_rules(db)
            flush_webhook_deliveries(db)
        except Exception:
            pass
        finally:
            db.close()


def start_scheduler() -> None:
    global _started, _thread
    if _started or not settings.SCHEDULER_ENABLED:
        return
    _started = True
    _thread = threading.Thread(target=_loop, name="khub-scheduler", daemon=True)
    _thread.start()
