
# ClassCue

### Every lesson. Better understood.

AI-powered classroom quality assessment and lesson intelligence.

ClassCue transforms recorded online classes into structured, evidence-based assessments, helping academic quality teams understand teaching effectiveness, student engagement and opportunities for improvement.

Developed for the Humaniti AI 24-Hour Build Challenge.

---

## Overview

Evaluating recorded online classes manually requires considerable time and effort. Traditional quantitative indicators, such as question frequency or speaking duration, cannot independently determine whether a class is effective.

ClassCue combines speech transcription, contextual AI reasoning, timestamp-linked evidence and supplementary media analysis to provide an interpretable classroom assessment.

The application uses local AI inference to minimise external processing of confidential classroom recordings and eliminate dependency on paid AI APIs.

## Key Features

- Video recording upload and preview.
- Recording ingestion through supported URLs.
- YouTube, Google Drive and direct video URL support, subject to source accessibility.
- Automatic speech transcription using Faster Whisper.
- Segmented analysis of long classroom recordings.
- AI-generated classroom quality assessments.
- Poor, Average, Good and Excellent quality classifications when sufficient evidence is available.
- Evidence-linked strengths, concerns and observations.
- Timestamp-based navigation to relevant recording sections.
- Dimension-level assessment and evidence coverage.
- Actionable teaching improvement recommendations when supported by evidence.
- Structured lesson summaries and learning objectives.
- Automatically generated lesson chapters.
- Searchable transcripts.
- Audio and visual quality diagnostics.
- Downloadable PDF and JSON assessment reports.
- Stage-based processing progress.
- Optional NVIDIA GPU acceleration.
- Local AI inference without paid API requirements.

## Assessment Framework

ClassCue evaluates classroom quality across six dimensions.

| Dimension | Weight |
|---|---:|
| Engagement and Inclusion | 25% |
| Rapport and Communication | 25% |
| Teaching Effectiveness | 20% |
| Lesson Structure | 15% |
| Learning Reinforcement | 5% |
| Technical Presentation | 10% |
| **Total** | **100%** |

The framework was informed by the supplied classroom feedback and exploratory transcript analysis.

These weights are prototype design decisions, not an officially validated educational assessment standard.

### Classification

| Score | Classification |
|---|---|
| 85–100 | Excellent |
| 70–84.99 | Good |
| 50–69.99 | Average |
| Below 50 | Poor |

AI-generated criterion scores are aggregated using configurable rubric weights.

Unsupported criteria remain unassessed rather than being assigned zero automatically. An overall classification is withheld when minimum evidence coverage requirements are not met.

Technical media measurements are currently supplementary and do not directly determine the final classroom quality score.

## Processing Pipeline

```mermaid
flowchart TD
    A[Recording Upload or URL] --> B[Media Validation]
    B --> C[Recording Preview]
    C --> D[Audio Extraction]
    D --> E[Speech Transcription]
    E --> F[Transcript Segmentation]
    D --> G[Audio Diagnostics]
    C --> H[Visual Diagnostics]
    F --> I[AI Evidence Extraction]
    I --> J[Segment Assessment]
    J --> K[Evidence Verification]
    K --> L[Whole-Class Assessment]
    L --> M[Weighted Classification]
    M --> N[Interactive Assessment Dashboard]
    G --> N
    H --> N
    N --> O[PDF and JSON Reports]
```

Long recordings are divided into overlapping analysis windows to reduce language model context limitations and preserve continuity between segments.

Evidence references are checked against the source transcript before being used in the final assessment.

## Architecture

ClassCue follows a layered architecture with separation of domain logic, application orchestration, infrastructure services and presentation.

```text
ClassCue/
├── app.py
├── classcue/
│   ├── domain/
│   ├── application/
│   ├── infrastructure/
│   ├── presentation/
│   └── prompts/
├── tests/
├── tools/
├── docs/
├── .streamlit/
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-gpu.txt
├── setup_classcue.bat
├── start_classcue.bat
└── README.md
```

### Domain Layer

Contains assessment entities, rubric definitions, enumerations and service contracts.

### Application Layer

Handles transcript segmentation, evidence extraction, evidence verification, scoring, final assessment and pipeline orchestration.

### Infrastructure Layer

Provides implementations for media processing, speech transcription, local AI inference, recording downloads and audio-visual diagnostics.

### Presentation Layer

Provides the Streamlit interface, visual styling and report generation.

### Design Principles

- Separation of concerns.
- Single responsibility.
- Dependency abstraction.
- Modular service implementations.
- Structured and validated AI responses.
- Configurable assessment criteria.
- Maintainable processing pipeline.
- Evidence traceability.

The architecture allows individual AI providers and processing services to be improved or replaced without redesigning the entire application.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.12 |
| User Interface | Streamlit |
| Local Language Model | Qwen 2.5 3B |
| AI Runtime | Ollama |
| Speech Recognition | Faster Whisper |
| Inference Engine | CTranslate2 |
| Media Processing | FFmpeg and FFprobe |
| Computer Vision | OpenCV |
| Data Validation | Pydantic |
| Data Processing | NumPy and Pandas |
| Visualisation | Plotly |
| PDF Generation | ReportLab |
| Subtitle Processing | WebVTT and SRT |
| URL Ingestion | HTTPX, yt-dlp and gdown |
| Configuration | Environment variables |
| Version Control | Git |

## Installation

### Prerequisites

- Python 3.12.
- FFmpeg and FFprobe available in PATH.
- Ollama installed and running.
- Git for cloning the repository.
- Sufficient RAM and storage for local AI models.
- NVIDIA GPU with compatible drivers, optional.

Download external dependencies from their official websites:

- Python: https://www.python.org/downloads/
- FFmpeg: https://ffmpeg.org/download.html
- Ollama: https://ollama.com/download
- Git: https://git-scm.com/downloads

### Windows Quick Start

Open a Command Prompt in the project directory.

Run:

```cmd
setup_classcue.bat
```

The setup script prepares the virtual environment, installs dependencies, preserves existing configuration and downloads the required Ollama model.

Optional NVIDIA GPU dependencies can be selected during installation.

Launch the application:

```cmd
start_classcue.bat
```

Open:

http://localhost:8501

If the default port is occupied, use the local URL displayed in the terminal.

### Manual Installation

Create a virtual environment:

```cmd
py -3.12 -m venv .venv
```

Activate it:

```cmd
.venv\Scripts\activate.bat
```

Install dependencies:

```cmd
python -m pip install -r requirements.txt
```

Prepare configuration if an environment file does not already exist:

```cmd
if not exist .env copy .env.example .env
```

Ensure Ollama is running and download the language model:

```cmd
ollama pull qwen2.5:3b
```

Launch ClassCue:

```cmd
start_classcue.bat
```

Faster Whisper downloads its transcription model on first use if it is not already cached.

## Configuration

ClassCue uses environment variables for AI and transcription settings.

Default configuration:

```env
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
WHISPER_MODEL=base
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

### Optional GPU Acceleration

Install the optional GPU dependencies:

```cmd
python -m pip install -r requirements-gpu.txt
```

For compatible NVIDIA hardware, update the local `.env` file:

```env
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=int8_float16
```

Use the provided startup script to configure the required Windows CUDA library paths.

CPU-based transcription remains available for systems without compatible NVIDIA hardware.

Ollama manages language model acceleration separately.

## Usage

1. Launch ClassCue.
2. Upload a recording or provide a supported recording URL.
3. Prepare and preview the recording.
4. Select the available assessment mode.
5. Start classroom assessment.
6. Monitor the processing stages.
7. Review the overall classification and assessment dimensions.
8. Explore timestamp-linked evidence, transcripts and lesson chapters.
9. Review coaching recommendations and media diagnostics.
10. Export the assessment as PDF or JSON.

Processing time depends on recording duration, available hardware, transcription settings and language model performance.

## Research and Experimentation

Development included exploratory analysis of twelve supplied transcripts, comparison of classroom feedback, assessment prompt refinement, evidence validation experiments and GPU performance optimisation.

The research examined why individual behavioural indicators cannot reliably establish classroom quality without contextual interpretation.

Experiments also identified limitations in numerical scoring consistency and small-model reasoning.

Detailed findings, unsuccessful approaches and design decisions are documented separately:

- [Research and Experimentation](docs/RESEARCH.md)
- [Architecture and Design](docs/ARCHITECTURE.md)
- [Installation and Troubleshooting](docs/INSTALLATION.md)

## Privacy and Data Handling

ClassCue is designed around local processing of classroom recordings.

- Speech transcription and language model inference run locally under the default configuration.
- Recordings and transcripts are excluded from version control.
- Temporary processing files are managed through application workspaces.
- Environment configuration and credentials are excluded from version control.
- No paid external AI API is required.
- External recording URLs require network access.
- Initial dependency and model downloads require internet access.

The supplied classroom recordings, original transcripts and confidential feedback are not distributed with this repository.

Only recordings that the user is authorised to process should be submitted.

Confidential classroom material must not be exposed through public deployments or shared reports.

## Validation

Development verification included:

- Python dependency consistency checks.
- Core application import checks.
- Application startup checks.
- Local Ollama inference tests.
- GPU transcription inference tests.
- Transcript segmentation and evidence extraction experiments.
- Classroom recording processing experiments.
- Structured assessment response validation.

Development was performed on Windows using Python 3.12.10 and an NVIDIA RTX 3050 laptop GPU.

A fresh installation on another machine has not yet been independently verified.

The available experiments are exploratory and do not constitute a statistically validated accuracy benchmark.

## Known Limitations

- Small language models may produce inconsistent or inflated assessments.
- Transcript evidence verification confirms source references, not the correctness of every AI interpretation.
- Speaker attribution is limited.
- Audio and visual diagnostics use heuristic measurements rather than semantic video understanding.
- Technical presentation measurements are not directly integrated into the final weighted classification.
- Non-classroom recordings may be incorrectly interpreted as classroom content.
- Multilingual transcription and assessment quality may vary.
- URL ingestion depends on external platform restrictions and recording accessibility.
- Coaching recommendations depend on available evidence and model reasoning.
- Long recordings may require substantial processing time.
- The available development dataset is small and was not an independent blind evaluation set.
- PDF rendering of some non-Latin scripts may be limited.

ClassCue is an assessment assistance prototype, not a replacement for qualified human academic reviewers.

## Future Improvements

- Improved teacher and student speaker attribution.
- Stronger multilingual assessment.
- Semantic understanding of visual teaching content.
- Improved classroom relevance detection.
- Independent criterion-level scoring.
- Larger model support.
- Calibration against a larger independently labelled dataset.
- Improved technical presentation assessment.
- More comprehensive automated testing.
- Authenticated multi-user deployment.
- Persistent assessment history with appropriate privacy controls.

## Project Status

Functional AI classroom assessment prototype developed within a time-limited build challenge.

Further calibration, independent validation and deployment hardening are required before production use.

## Author

Nusli Bava M I

Software Engineer

Developed for the Humaniti AI 24-Hour Build Challenge.

---

**ClassCue — Every lesson. Better understood.**
