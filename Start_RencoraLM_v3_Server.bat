@echo off
REM Start RencoraLM v3 as a local server (port 5151), then in the UI under
REM Settings -> select the "RencoraLM v3" model. Close the window to stop.
setlocal
python "%~dp0tools\rencora_lm_server.py" --port 5151
pause
