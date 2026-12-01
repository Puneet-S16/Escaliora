"""Create a local Compose environment with per-installation credentials."""

import os
import secrets
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    example = (root / ".env.example").read_text(encoding="utf-8")
    environment = example.replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n")
    environment = environment.replace("SESSION_SECRET=\n", f"SESSION_SECRET={secrets.token_hex(32)}\n")
    try:
        with open(
            root / ".env", "x", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)
        ) as destination:
            destination.write(environment)
    except FileExistsError:
        raise SystemExit(".env already exists. Review it before starting Compose.") from None
    print("Created .env with local database and session credentials.")


if __name__ == "__main__":
    main()
