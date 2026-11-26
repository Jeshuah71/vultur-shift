import json
import sys
from pathlib import Path
from datetime import datetime, timezone


def main() -> None:
    event = json.load(sys.stdin)

    event_name = event.get("hook_event_name", "unknown")
    tool_name = event.get("tool_name", "unknown")

    timestamp = datetime.now(timezone.utc).isoformat()

    message = (
        f"[{timestamp}] Event: {event_name}, "
        f"Tool: {tool_name}"
    )

    log_path = Path(__file__).resolve().parent / "audit.log"

    with log_path.open("a", encoding="utf-8") as log:
        log.write(message + "\n")

    print(message, file=sys.stderr)


if __name__ == "__main__":
    main()