"""
core/tunnel.py — optional internet connectivity for the RENCORA Remote Dashboard.

Makes the dashboard reachable from anywhere on the internet (e.g. over
mobile data when phone and PC are NOT on the same Wi-Fi), completely
without port forwarding in the router or DynDNS. Uses Cloudflare's free
"Quick Tunnel" (cloudflared) — a signed, public
https://*.trycloudflare.com link that internally points to the local
dashboard server.

If cloudflared is not available (not installed, no internet to download
it, etc.), RENCORA stays fully usable in local Wi-Fi mode — this module
is purely additive and must never block or crash the rest of the app.

Bonus: since Cloudflare issues a real, valid TLS certificate at the
public end, the "self-signed certificate" warning that you normally have
to dismiss once on IP:PORT access in the same Wi-Fi also disappears.
"""

import asyncio
import hashlib
import platform
import re
import shutil
import sys
from pathlib import Path
from typing import Optional


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = _get_base_dir()
BIN_DIR  = BASE_DIR / "bin"

_URL_RE = re.compile(r"https://[a-zA-Z0-9\-]+\.trycloudflare\.com")


# Pinned cloudflared version with known SHA-256 checksums. No
# "latest": a fixed version is reproducible and can be verified against a
# known hash, so that a tampered or substituted binary is never
# executed (supply-chain protection).
PINNED_VERSION = "2026.7.3"
_RELEASE_BASE = "https://github.com/cloudflare/cloudflared/releases/download"

_DOWNLOAD_URLS = {
    "Windows": f"{_RELEASE_BASE}/{PINNED_VERSION}/cloudflared-windows-amd64.exe",
    "Linux":   f"{_RELEASE_BASE}/{PINNED_VERSION}/cloudflared-linux-amd64",
}

_EXPECTED_SHA256 = {
    "Windows": "8635da433b6df8194746e88ed9d2589566c20e38bfc2a80e431a348b7c765841",
    "Linux":   "9d71c677db00134c1bd4144b7783486b654ad281b1ea62b4972098d19f770f17",
}


def _binary_name() -> str:
    return "cloudflared.exe" if platform.system() == "Windows" else "cloudflared"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify(path: Path) -> bool:
    """Checks the file against the pinned SHA-256 sum of the respective
    platform. For platforms without a known hash, it is not blocked."""
    expected = _EXPECTED_SHA256.get(platform.system())
    if not expected:
        return True
    try:
        return _sha256(path).lower() == expected.lower()
    except Exception:
        return False


def find_cloudflared() -> Optional[Path]:
    """Looks for cloudflared: prefers the self-managed binary in BASE_DIR/bin/
    verified against the pinned checksum. A file there with a wrong hash is
    discarded (it may have been substituted). Then PATH."""
    local = BIN_DIR / _binary_name()
    if local.exists():
        if _verify(local):
            return local
        print("[Tunnel] The local cloudflared binary does not match the "
              "expected checksum and is ignored.")
        try:
            local.unlink()
        except Exception:
            pass
    found = shutil.which("cloudflared")
    if found:
        return Path(found)
    return None


def download_cloudflared() -> Optional[Path]:
    """Downloads the pinned cloudflared version (Windows/Linux amd64) and
    verifies it against the known SHA-256 sum. On mismatch the file is
    discarded. Called in a thread, never in the event loop."""
    system = platform.system()
    url = _DOWNLOAD_URLS.get(system)
    if not url:
        print(f"[Tunnel] No auto-download for {system}. "
              f"Please install cloudflared manually: "
              f"https://github.com/cloudflare/cloudflared/releases")
        return None
    try:
        import requests
        BIN_DIR.mkdir(parents=True, exist_ok=True)
        dest = BIN_DIR / _binary_name()
        print(f"[Tunnel] Downloading cloudflared {PINNED_VERSION} (one-time, ~30 MB)...")
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    f.write(chunk)
        if not _verify(dest):
            print("[Tunnel] The checksum of the downloaded cloudflared does not "
                  "match — file discarded (possible tampering).")
            try:
                dest.unlink()
            except Exception:
                pass
            return None
        if system != "Windows":
            dest.chmod(0o755)
        print(f"[Tunnel] cloudflared ready and verified: {dest}")
        return dest
    except Exception as e:
        print(f"[Tunnel] Download failed: {e}")
        return None


class CloudflareTunnel:
    """Manages an optional `cloudflared tunnel --url ...` background
    process and provides the public URL as soon as it is known.

    status: "idle" | "starting" | "running" | "failed" | "disabled"
    """

    def __init__(self, local_port: int, use_ssl: bool = False):
        self._local_port = local_port
        self._use_ssl     = use_ssl
        self.url: Optional[str] = None
        self.status: str = "idle"
        self._proc = None

    def _origin(self) -> str:
        proto = "https" if self._use_ssl else "http"
        return f"{proto}://127.0.0.1:{self._local_port}"

    async def run_forever(self) -> None:
        binary = find_cloudflared()
        if not binary:
            self.status = "starting"
            binary = await asyncio.to_thread(download_cloudflared)
        if not binary:
            self.status = "disabled"
            return

        args = [str(binary), "tunnel", "--url", self._origin()]
        if self._use_ssl:
            args += ["--no-tls-verify"]


        extra_kwargs = {}
        if sys.platform == "win32":
            import subprocess as _subprocess
            extra_kwargs["creationflags"] = _subprocess.CREATE_NO_WINDOW

        while True:
            self.status = "starting"
            self.url = None
            start_time = asyncio.get_event_loop().time()
            try:
                self._proc = await asyncio.create_subprocess_exec(
                    *args,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                    **extra_kwargs,
                )
                async for raw in self._proc.stdout:
                    line = raw.decode(errors="ignore")
                    m = _URL_RE.search(line)
                    if m and not self.url:
                        self.url = m.group(0)
                        self.status = "running"
                        print(f"[Tunnel] Internet access ready: {self.url}")
                await self._proc.wait()
            except FileNotFoundError:
                self.status = "disabled"
                return
            except Exception as e:
                print(f"[Tunnel] Error: {e}")


            crashed_instantly = (asyncio.get_event_loop().time() - start_time) < 3.0
            if crashed_instantly:
                self._quick_fail_count = getattr(self, "_quick_fail_count", 0) + 1
            else:
                self._quick_fail_count = 0

            if self._quick_fail_count >= 5:
                self.status = "disabled"
                self.url = None
                print(
                    "[Tunnel] cloudflared keeps crashing immediately — "
                    "the internet tunnel is disabled. RENCORA continues to run "
                    "normally on the local Wi-Fi. Possible causes: antivirus/"
                    "firewall blocking cloudflared.exe, or no internet."
                )
                return


            self.status = "failed"
            self.url = None
            await asyncio.sleep(10)

    def stop(self) -> None:
        if self._proc and self._proc.returncode is None:
            try:
                self._proc.terminate()
            except Exception:
                pass
