import json
import sys

from app.extract import parse

if __name__ == "__main__":
    try:
        pages = parse(sys.stdin.buffer.read(), sys.argv[1])
    except Exception as exc:  # noqa: BLE001
        pages = (
            str(exc)
            if type(exc) is ValueError
            and str(exc)
            in {
                "Encrypted PDF unsupported",
                "PDF page limit exceeded",
                "Text limit exceeded",
                "Empty or scanned page. OCR unsupported",
                "Unsupported text",
            }
            else "Invalid or unsupported file"
        )
    print(json.dumps(pages))
