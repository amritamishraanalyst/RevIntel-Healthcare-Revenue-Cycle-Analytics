"""Create a private Compose environment without replacing existing settings."""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    settings = template.replace(
        "POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n"
    )
    try:
        with (ROOT / ".env").open("x", encoding="utf-8") as output:
            output.write(settings)
    except FileExistsError:
        print("Existing .env preserved.")
    else:
        print("Created local .env.")


if __name__ == "__main__":
    main()
