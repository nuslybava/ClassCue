
@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo           Starting ClassCue
echo     Every lesson. Better understood.
echo ==========================================

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found.
    echo Run setup_classcue.bat first.
    exit /b 1
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    if errorlevel 1 exit /b 1
)

call .venv\Scripts\activate.bat
if errorlevel 1 exit /b 1

if exist "%CD%\.venv\Lib\site-packages\nvidia\cublas\bin" (
    set "PATH=%CD%\.venv\Lib\site-packages\nvidia\cublas\bin;%PATH%"
)

if exist "%CD%\.venv\Lib\site-packages\nvidia\cudnn\bin" (
    set "PATH=%CD%\.venv\Lib\site-packages\nvidia\cudnn\bin;%PATH%"
)

ollama list >nul 2>&1
if errorlevel 1 (
    echo ERROR: Ollama is not running.
    echo Start Ollama and try again.
    exit /b 1
)

echo Preparing local AI environment...

ollama stop qwen2.5:3b >nul 2>&1

echo Launching ClassCue...

python -m streamlit run app.py --server.address 127.0.0.1

exit /b %errorlevel%
