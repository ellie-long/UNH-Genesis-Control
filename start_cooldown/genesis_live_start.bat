@echo off
rem Start the Genesis live system in WSL (see Cooldown-Quick-Start-Guide.md).
rem Double-click, or run from a Windows terminal.  It runs start.sh from this
rem folder, wherever the repository is.  The window stays open for the
rem prompts (microwave READY) and the final summary.
wsl.exe --cd "%~dp0." -e bash -lc "./start.sh %*; echo; read -r -p 'Press Enter to close this window'"
