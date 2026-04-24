@echo off
set /p CID="Enter Client ID: "
set /p CSEC="Enter Client Secret: "
set /p SUBS="Enter Subscriptions (e.g. met eeg): "

py cortex_bridge.py --client_id "%CID%" --client_secret "%CSEC%" --subscriptions %SUBS%
pause
