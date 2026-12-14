import time

from app.indexing import tick
from app.workflow import process

if __name__ == "__main__":
    while True:
        try:
            processed = process()
            if not tick() and not processed:
                time.sleep(0.7)
        except Exception:  # noqa: BLE001
            print("Job transaction unavailable. Retrying.", flush=True)
            time.sleep(3)
