@echo off
rem Run one clip-engine pass. Task Scheduler calls this every 2 hours.
cd /d "%~dp0"
set PYTHONUTF8=1
python clipper.py >> log.txt 2>&1
