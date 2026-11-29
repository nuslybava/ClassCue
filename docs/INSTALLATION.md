
# Installation and Troubleshooting

## Supported Development Environment

ClassCue was developed and tested on Windows using:

- Python 3.12.10
- NVIDIA RTX 3050 laptop GPU
- Approximately 24 GB system RAM
- FFmpeg and FFprobe
- Ollama
- Qwen 2.5 3B

CPU-based transcription is available through the default configuration.

The supplied automation scripts target Windows.

## 1. Install Prerequisites

Install Python 3.12:

https://www.python.org/downloads/

Install FFmpeg:

https://ffmpeg.org/download.html

Install Ollama:

https://ollama.com/download

Install Git if required:

https://git-scm.com/downloads

Ensure Python Launcher, FFmpeg, FFprobe and Ollama are available through the command line.

Verify:

```cmd
py -3.12 --version
ffmpeg -version
ffprobe -version
ollama --version
git --version
```

## 2. Prepare the Application

Clone or download the repository.

Open Command Prompt in the ClassCue project directory.

Start Ollama before running the installation script.

```cmd
setup_classcue.bat
```

The setup script:

1. Checks Python availability.
2. Checks external dependencies.
3. Creates a virtual environment if required.
4. Installs application dependencies.
5. Offers optional NVIDIA GPU dependencies.
6. Preserves existing environment configuration.
7. Downloads the required language model.
8. Verifies Python dependencies and core imports.

Select N for optional GPU dependencies if compatible NVIDIA hardware is unavailable.

## 3. Launch the Application

```cmd
start_classcue.bat
```

Open the URL displayed in the terminal.

The default URL is:

http://127.0.0.1:8501

Streamlit may select another available port.

## 4. Manual Windows Installation

```cmd
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
ollama pull qwen2.5:3b
start_classcue.bat
```

## 5. Environment Configuration

The default `.env.example` contains:

```env
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
WHISPER_MODEL=base
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

Copy `.env.example` to `.env` when preparing a new installation.

Do not overwrite an existing working configuration unnecessarily.

## 6. Optional NVIDIA GPU Acceleration

Compatible NVIDIA hardware and drivers are required.

Activate the virtual environment:

```cmd
.venv\Scripts\activate.bat
```

Install optional GPU dependencies:

```cmd
python -m pip install -r requirements-gpu.txt
```

Update the local `.env` configuration:

```env
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=int8_float16
```

Launch using:

```cmd
start_classcue.bat
```

The startup script adds installed NVIDIA library directories to the Windows process PATH.

GPU compatibility depends on the installed hardware, driver and inference library versions.

Ollama independently manages its language model acceleration.

## 7. First Assessment

The Faster Whisper model is downloaded automatically on first use if it is not already cached.

Initial installation and model downloads require internet access.

Subsequent inference can operate locally once the required models are available.

Recording URL ingestion continues to require network access.

For an initial test, use a short authorised recording containing intelligible classroom dialogue.

Long recordings require additional processing time.

## 8. Troubleshooting

### Python Not Found

Verify:

```cmd
py -3.12 --version
```

Install Python 3.12 with the Python Launcher if unavailable.

### pip Executable Blocked

Use:

```cmd
python -m pip install -r requirements.txt
```

instead of invoking pip.exe directly.

### FFmpeg or FFprobe Not Found

Verify:

```cmd
where ffmpeg
where ffprobe
```

Install FFmpeg and ensure both executables are available in PATH.

Restart the terminal after modifying PATH.

### Ollama Not Running

Start the Ollama application.

Verify:

```cmd
ollama list
```

If necessary, start the Ollama service in a separate terminal:

```cmd
ollama serve
```

Do not start a second service if Ollama is already running.

### Required Model Missing

```cmd
ollama pull qwen2.5:3b
```

### GPU Library Errors

Errors involving cublas64_12.dll or cudnn64_9.dll may indicate missing NVIDIA runtime libraries or incorrect library paths.

Install the optional GPU requirements and use the provided startup script.

If GPU inference remains unavailable, configure CPU transcription:

```env
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

### Insufficient GPU Memory

Close unnecessary GPU-intensive applications.

Inspect loaded Ollama models:

```cmd
ollama ps
```

Unload the configured model before starting another assessment if necessary:

```cmd
ollama stop qwen2.5:3b
```

CPU transcription can be used when GPU memory is insufficient.

### Dependency Conflicts

Activate the project virtual environment and run:

```cmd
python -m pip check
```

The requirements files contain versions verified in the development environment.

### Recording URL Fails

YouTube and Google Drive ingestion may fail because of platform restrictions, authentication requirements or unavailable recordings.

Use the recording upload option as an alternative.

Do not bypass access restrictions or upload confidential material to unauthorised services.

### Assessment Returns Insufficient Evidence

This can occur when the AI cannot produce sufficient supported criterion scores.

Review the available evidence, transcript and assessment limitations.

An insufficient-evidence result is not automatically equivalent to Poor classroom quality.

### Streamlit Port Already Occupied

Use the URL displayed in the startup terminal.

### Streamlit Deprecation Warning

The current implementation may display a warning concerning st.components.v1.html.

This warning was observed during successful application startup.

Migration to the recommended replacement is a future maintenance task.

## 9. Development Verification

```cmd
python -m pip check
python -m compileall -q app.py classcue
python -c "from classcue.application.pipeline import ClassroomPipeline; print('Core imports successful')"
```

The tests directory also contains development smoke-test utilities.

Some utilities require an authorised recording or transcript supplied separately.

Confidential development data is not distributed with the repository.

## 10. Deployment Considerations

The default application requires a reachable Ollama runtime and sufficient computing resources for transcription and assessment.

Static website hosting alone cannot run the application.

A remote deployment requires a compatible Python environment, FFmpeg, AI model runtime and appropriate computing resources.

Confidential recordings must only be processed using organiser-authorised infrastructure.

Public deployment requires authentication, isolation, upload controls and secure temporary data management.

## 11. Verification Status

The application startup, installed dependency consistency and local GPU inference were verified in the development environment.

A completely fresh installation on a separate computer has not been independently tested.

Cross-platform installation and production deployment require additional validation.
