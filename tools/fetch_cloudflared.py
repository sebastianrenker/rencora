"""Ensures before the build that bin/cloudflared.exe is present and verified
against the pinned SHA-256 sum. The binary is deliberately not in the
repository (size); it is fetched here reproducibly and checked.

Uses the download/verification logic from core/tunnel.py (same pinned
version and checksum as at runtime)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import tunnel


def main() -> int:
    dest = tunnel.BIN_DIR / tunnel._binary_name()
    if dest.exists() and tunnel._verify(dest):
        print(f"[fetch] cloudflared already present and verified: {dest}")
        return 0
    print(f"[fetch] Fetching cloudflared {tunnel.PINNED_VERSION} ...")
    p = tunnel.download_cloudflared()
    if p and tunnel._verify(p):
        print(f"[fetch] cloudflared ready and verified: {p}")
        return 0
    print("[fetch] cloudflared could not be fetched and verified.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
