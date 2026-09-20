# RENCORA v7

Personal desktop AI assistant by Renker Industries for Windows, macOS, and Linux.
RENCORA combines real-time voice, screen and camera perception, system control, and
persistent memory in a native PyQt6 interface.

Security-conscious, but not an externally audited production system. Security model,
privacy, and known limits: [SECURITY.md](SECURITY.md).

## Features

- Real-time voice dialog (Gemini Live API)
- System control: applications, files, terminal commands
- Screen and webcam analysis
- Multi-step task planning via agents
- Persistent memory
- Remote control from a smartphone over an encrypted tunnel
- Selectable text/agent model: local Ollama or your own RencoraLM v3

## Requirements

- Windows 10/11 (installer) — macOS/Linux via the source route
- Microphone
- Gemini API key (free, link in the setup)
- Source route only: Python 3.11 or 3.12

## Installation (Windows)

Download and run the ready-made installer — no Python needed:

1. **[Download RENCORA_Setup.exe](https://github.com/sebastianrenker/rencora/releases/latest)**
2. Double-click, follow the wizard.
3. On first start, enter the Gemini key. The key is available for free via the
   clickable link right in the setup window
   ([Google AI Studio](https://aistudio.google.com/app/apikey)).

## From source (developers)

```bat
git clone https://github.com/sebastianrenker/rencora.git
cd rencora
install.bat
python main.py
```

All platforms: `pip install -r requirements.txt`, `playwright install`,
`python main.py`.

## Build it yourself

Produces the app folder **and** the Windows installer `installer/Output/RENCORA_Setup.exe`
(requires [Inno Setup 6](https://jrsoftware.org/isdl.php)):

```bat
build.bat
```

On a git tag `v*`, the GitHub Action builds the installer automatically and attaches
it to the release.

## Security & privacy

- The Gemini key is stored encrypted via Windows DPAPI (bound to the user account),
  never in plaintext, never in the repository or the .exe.
- For fully local operation without Google, you can select your own RencoraLM v3 or
  Ollama as the text/agent model.
- Details, threat model, and limits: [SECURITY.md](SECURITY.md).

## License

For personal, non-commercial use only. © Renker Industries.
