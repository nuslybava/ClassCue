
# ClassCue Architecture

## 1. Architectural Overview

ClassCue uses a layered, modular architecture that separates assessment rules, application workflows, infrastructure implementations and presentation.

The design is inspired by Clean Architecture and SOLID principles.

The objective is maintainability, extensibility and separation of responsibilities rather than unnecessary architectural complexity.

## 2. High-Level Architecture

```mermaid
flowchart TD
    UI[Streamlit Presentation]
    APP[Application Services]
    DOMAIN[Domain Models and Contracts]
    INFRA[Infrastructure Services]
    AI[Ollama and Qwen]
    STT[Faster Whisper]
    MEDIA[FFmpeg and OpenCV]

    UI --> APP
    APP --> DOMAIN
    INFRA --> DOMAIN
    APP --> INFRA
    INFRA --> AI
    INFRA --> STT
    INFRA --> MEDIA
```

Application orchestration currently constructs concrete infrastructure services. Dependency inversion is supported through service contracts but is not fully enforced throughout the composition layer.

## 3. Domain Layer

Location: `classcue/domain/`

Responsibilities:

- Recording entities.
- Transcript segments.
- Timestamp ranges.
- Evidence models.
- Assessment dimensions.
- Quality classifications.
- Recommendations.
- Rubric definitions.
- Service contracts.

The domain layer represents the core classroom assessment concepts.

## 4. Application Layer

Location: `classcue/application/`

### ClassroomPipeline

Coordinates recording processing and assessment generation.

Responsibilities include:

- Recording validation.
- Audio extraction.
- Transcript generation.
- Media diagnostics.
- Transcript assessment.
- Whole-class assessment.
- Progress updates.
- Temporary processing resource management.

### TranscriptSegmenter

Divides long transcripts into overlapping analysis windows.

Provides stable cue references and manageable language model input.

### SegmentAnalyzer

Coordinates contextual evidence extraction and segment-level AI assessment.

Validates structured responses and supporting cue references.

### EvidenceVerifier

Checks transcript references and constructs timestamp-linked evidence.

Deduplicates repeated observations from overlapping windows.

### AssessmentService

Coordinates assessment across transcript windows.

Tracks completed and failed segments and collects evidence and limitations.

### AssessmentFinalizer

Consolidates segment-level observations into a whole-class assessment.

Validates evidence references and prepares dimension scores, recommendations and lesson summaries.

### Scoring

Aggregates available criterion scores using rubric weights.

Handles insufficient criterion coverage and quality classification.

## 5. Infrastructure Layer

Location: `classcue/infrastructure/`

### Media Processing

Uses FFmpeg and FFprobe for recording inspection and audio extraction.

### Speech Transcription

Uses Faster Whisper to convert audio into timestamped transcript segments.

Supports CPU inference and optional compatible NVIDIA GPU acceleration.

Subtitle-reading functionality supports VTT and SRT inputs within the processing infrastructure.

### AI Provider

Uses Ollama to communicate with the local Qwen language model.

Responsibilities include:

- Model availability checks.
- Structured response generation.
- Schema validation.
- Retry handling.
- AI-related error reporting.

### Recording Download

Supports recording ingestion through compatible direct URLs, YouTube and Google Drive.

URL availability and platform restrictions may prevent successful ingestion.

### Media Diagnostics

Uses audio measurements and OpenCV frame analysis to identify potential technical quality concerns.

## 6. Presentation Layer

Location: `classcue/presentation/` and `app.py`

Responsibilities:

- Recording upload and preview.
- Assessment progress presentation.
- Interactive recording playback.
- Quality assessment dashboard.
- Evidence navigation.
- Transcript presentation.
- Lesson summaries and chapters.
- Coaching recommendations.
- Media diagnostics.
- PDF and JSON report export.

Streamlit provides the application interface.

ReportLab provides PDF generation.

## 7. Assessment Sequence

```mermaid
sequenceDiagram
    participant U as User
    participant P as Presentation
    participant A as Pipeline
    participant T as Transcription
    participant M as Media Analysis
    participant L as Local AI
    participant S as Scoring

    U->>P: Upload recording or provide URL
    P->>A: Validate recording
    A-->>P: Recording metadata
    P-->>U: Preview recording
    U->>P: Start assessment
    P->>A: Run processing pipeline
    A->>T: Generate transcript
    T-->>A: Timestamped transcript
    A->>M: Analyse media quality
    M-->>A: Technical observations
    loop Transcript windows
        A->>L: Extract contextual evidence
        L-->>A: Evidence candidates
        A->>L: Assess segment
        L-->>A: Structured segment assessment
    end
    A->>L: Generate whole-class assessment
    L-->>A: Criterion scores and recommendations
    A->>S: Calculate weighted result
    S-->>A: Classification and coverage
    A-->>P: Assessment result
    P-->>U: Interactive dashboard
```

## 8. Design Principles

### Single Responsibility

Dedicated services handle transcription, media processing, evidence validation, scoring and report generation.

### Open/Closed Principle

Rubric configuration and AI provider abstractions provide extension points for future assessment strategies.

### Liskov Substitution

Provider contracts establish expected behaviours for alternative implementations.

Full substitutability has not been independently verified across multiple providers.

### Interface Segregation

Focused service contracts separate AI generation and transcription responsibilities.

### Dependency Inversion

Application logic uses service abstractions where practical.

Concrete service construction remains part of the current pipeline composition.

## 9. Structured AI Responses

Pydantic models define expected AI response structures.

The application validates:

- Assessment dimensions.
- Numerical score ranges.
- Evidence references.
- Required response fields.
- Recommendation structures.
- Timestamp ranges.

Invalid responses may trigger retries or be excluded from assessment.

Schema validation improves structural reliability but does not guarantee factual correctness.

## 10. Scoring Design

Criterion scores are generated by the AI and validated against available evidence.

Available scores are combined using configured rubric weights.

Missing criteria are represented as unassessed.

The minimum weighted criterion coverage is 60%.

The final score is normalised using the weights of assessed criteria.

A classification is also withheld when transcript segment coverage falls below the configured finalisation requirement.

This avoids treating missing evidence as automatically poor performance.

Technical media diagnostics currently remain supplementary.

## 11. Progress Reporting

Processing stages provide application progress callbacks.

Progress includes stage descriptions and segment completion information where available.

Progress updates reflect completed processing stages rather than a simulated countdown.

Because the application uses synchronous processing, updates occur when the relevant services report progress.

## 12. Error Handling

The application includes handling for:

- Unsupported recordings.
- Invalid media metadata.
- Missing audio.
- Recording download failures.
- AI model availability issues.
- Invalid AI responses.
- Failed transcript analysis windows.
- Insufficient assessment evidence.
- Temporary processing cleanup.

Partial failures may be reflected in assessment limitations.

## 13. Privacy Architecture

Default inference runs locally.

Temporary recording workspaces are used during processing.

Confidential datasets, generated reports, local credentials and environment files are excluded from version control.

The application is launched on localhost by default.

Public or shared deployment requires additional access controls, resource management and privacy review.

## 14. Extensibility

Potential extensions include:

- Alternative language model providers.
- Improved speech recognition models.
- Speaker diarisation.
- Semantic visual analysis.
- Independent criterion assessment services.
- Background processing workers.
- Persistent storage.
- Authenticated multi-user access.
- Institutional rubric profiles.

## 15. Architectural Limitations

The current implementation is a time-limited prototype.

It does not provide a production-grade distributed processing system, persistent assessment database or comprehensive multi-user isolation.

Some infrastructure services are constructed directly by the application pipeline.

Further automated testing, security review and deployment hardening are required.
