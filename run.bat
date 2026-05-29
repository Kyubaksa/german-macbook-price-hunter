@echo off
REM MacBook Air 최저가 격파 — 빠른 실행 스크립트 (Windows)
SET "UV_PATH=C:\Users\%USERNAME%\.local\bin"
SET "PATH=%UV_PATH%;%PATH%"
SET "PYTHONUTF8=1"
SET "PYTHONIOENCODING=utf-8"

IF "%1"=="demo" (
    .venv\Scripts\python.exe -X utf8 main.py --demo
) ELSE IF "%1"=="save" (
    .venv\Scripts\python.exe -X utf8 main.py --save
) ELSE IF "%1"=="a" (
    .venv\Scripts\python.exe -X utf8 main.py --agent a
) ELSE IF "%1"=="b" (
    .venv\Scripts\python.exe -X utf8 main.py --agent b
) ELSE IF "%1"=="c" (
    .venv\Scripts\python.exe -X utf8 main.py --agent c
) ELSE (
    .venv\Scripts\python.exe -X utf8 main.py
)
