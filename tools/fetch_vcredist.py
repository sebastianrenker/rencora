"""Downloads the official Microsoft Visual C++ 2015-2022 x64 Redistributable
(vc_redist.x64.exe) into installer/, so the Windows installer can install it
alongside if needed. Without this runtime Qt6 fails with
"DLL load failed while importing QtCore".

Called by build.bat and the CI before the installer build. The file is
deliberately not in the repository (size); it is fetched reproducibly.
"""

import sys
from pathlib import Path

URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
DEST = Path(__file__).resolve().parent.parent / "installer" / "vc_redist.x64.exe"


def main() -> int:
    if DEST.exists() and DEST.stat().st_size > 1_000_000:
        print(f"[fetch] vc_redist already present: {DEST}")
        return 0
    try:
        import requests
        DEST.parent.mkdir(parents=True, exist_ok=True)
        print("[fetch] Downloading vc_redist.x64.exe ...")
        with requests.get(URL, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(DEST, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    f.write(chunk)
        if DEST.stat().st_size < 1_000_000:
            print("[fetch] Downloaded file too small — discarded.", file=sys.stderr)
            DEST.unlink(missing_ok=True)
            return 1
        print(f"[fetch] vc_redist ready: {DEST} ({DEST.stat().st_size} B)")
        return 0
    except Exception as e:
        print(f"[fetch] vc_redist download failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
