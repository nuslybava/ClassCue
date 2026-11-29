
@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo         ClassCue Installation
echo ==========================================
echo.

echo [1/7] Checking Python 3.12...
py -3.12 --version
if errorlevel 1 (
    echo ERROR: Python 3.12 is required.
    echo Download: https://www.python.org/downloads/
    goto failed
)

echo [2/7] Checking external dependencies...

where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo ERROR: FFmpeg is not available in PATH.
    echo Download: https://ffmpeg.org/download.html
    goto failed
)

where ffprobe >nul 2>&1
if errorlevel 1 (
    echo ERROR: FFprobe is not available in PATH.
    goto failed
)

where ollama >nul 2>&1
if errorlevel 1 (
    echo ERROR: Ollama is not installed.
    echo Download: https://ollama.com/download
    goto failed
)

echo [3/7] Preparing virtual environment...

if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto failed
)

call .venv\Scripts\activate.bat
if errorlevel 1 goto failed

echo [4/7] Installing application dependencies...

python -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo.
choice /C YN /M "Install optional NVIDIA GPU dependencies"
if errorlevel 2 goto configuration

python -m pip install -r requirements-gpu.txt
if errorlevel 1 goto failed

:configuration
echo [5/7] Preparing environment configuration...

if not exist ".env" (
    copy ".env.example" ".env" >nul
    if errorlevel 1 goto failed
    echo Created .env with CPU defaults.
) else (
    echo Existing .env preserved.
)

echo [6/7] Preparing local AI model...

ollama list >nul 2>&1
if errorlevel 1 (
    echo ERROR: Ollama is not running.
    echo Start Ollama and run this setup again.
    goto failed
)

ollama pull qwen2.5:3b
if errorlevel 1 goto failed

echo [7/7] Verifying installation...

python -m pip check
if errorlevel 1 goto failed

python -c "from classcue.application.pipeline import ClassroomPipeline; print('Core application imports successful')"
if errorlevel 1 goto failed

echo.
echo ==========================================
echo       Installation completed
echo ==========================================
echo.
echo Run start_classcue.bat to launch ClassCue.
echo.
echo Whisper downloads its model on first use
echo if the model is not already cached.
echo.
echo For optional NVIDIA transcription support,
echo configure WHISPER_DEVICE=cuda and
echo WHISPER_COMPUTE_TYPE=int8_float16 in .env.
echo.

exit /b 0

:failed
echo.
echo Installation could not be completed.
echo Resolve the error above and try again.
exit /b 1
