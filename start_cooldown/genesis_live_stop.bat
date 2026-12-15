@echo off
rem Stop the Genesis live system in WSL and copy the data (PyNMR is left running).
rem Pass --cryo-readonly-kill if the cryo stop leaves cryo IOCs running.
wsl.exe --cd "%~dp0." -e bash -lc "./stop.sh %*; echo; read -r -p 'Press Enter to close this window'"
