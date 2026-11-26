import json
import sys


def main() -> None:
    event = json.load(sys.stdin)

    tool_input = event.get("tool_input", {})

    command = tool_input.get("command", "")

    if "FLAGFORGE_BLOCK_TEST" in command:
        print(
            "[Vultur Shift Security] Command blocked by policy.",
            file=sys.stderr
        )

        sys.exit(2)

    sys.exit(0)


if __name__ == "__main__":
    main()