
# Research and Experimentation

## 1. Research Objective

The objective of ClassCue is to investigate whether AI can assess the quality of recorded online classes using contextual evidence rather than relying exclusively on quantitative activity indicators.

The central research question is:

> What distinguishes an effective classroom session from a session that merely contains frequent interaction?

## 2. Dataset Exploration

The supplied dataset included classroom recordings and transcripts organised into six categories:

- Weak
- Average
- Good
- Excellent
- Quality issue
- Demo

Twelve transcripts were examined using an exploratory Python analysis utility.

The supplied human feedback was also considered when designing the assessment framework.

The recordings, original transcripts and confidential feedback are intentionally excluded from this repository.

The weak category informed the Poor classification. Quality issues were treated as potential concerns rather than automatically implying poor teaching quality.

## 3. Exploratory Methodology

The transcript research utility examined several observable indicators:

- Question frequency.
- Speaker transitions.
- Encouraging language.
- Understanding checks.
- Welcoming language.
- Explanatory language.
- Practice-related activities.
- Learning reinforcement.
- Supportive correction.

Indicators were identified using lightweight lexical and structural heuristics.

Counts were normalised per ten minutes using transcript end timestamps to reduce the influence of recording length.

These measurements were used for research and rubric design, not as direct classroom classification rules.

## 4. Exploratory Results

The following table contains selected aggregate measurements from the twelve-transcript exploration.

Values represent approximate detected occurrences per ten minutes of transcript duration.

| Category | Questions | Speaker transitions | Encouragement | Practice |
|---|---:|---:|---:|---:|
| Weak | 30.77 | 65.16 | 2.69 | 0.36 |
| Average | 39.46 | 44.64 | 0.36 | 0.74 |
| Good | 36.76 | 81.61 | 1.75 | 0.56 |
| Excellent | 51.55 | 134.10 | 6.00 | 3.24 |
| Quality issue | 33.34 | 59.03 | 0.98 | 2.32 |
| Demo | 42.66 | 93.53 | 6.12 | 0.46 |

Each category contained two transcripts.

### Observations

Excellent sessions demonstrated higher average speaker-transition frequency and encouragement in this small sample.

However, several findings challenged the assumption that individual activity indicators reliably represent classroom quality:

- Average sessions contained more detected questions than Good sessions.
- Weak sessions contained more detected encouragement than Good sessions.
- Weak sessions contained more speaker transitions than Average sessions.
- Quality-issue sessions contained relatively frequent practice-related language.
- Demo sessions demonstrated high encouragement without necessarily representing the same assessment context as regular classes.

These findings motivated contextual AI reasoning rather than fixed metric-based classification.

### Research Limitations

The dataset is too small to establish statistically reliable thresholds.

Lexical indicators can produce false positives and may miss multilingual expressions.

Speaker transitions do not independently establish teacher-student interaction quality.

Transcript end timestamps may differ from complete recording duration.

The available transcripts informed development and therefore do not constitute an independent blind evaluation dataset.

## 5. Meaningful and Potentially Misleading Signals

### Potentially Meaningful Signals

- Individual student consideration.
- Relevant questioning.
- Meaningful responses to student difficulties.
- Constructive feedback.
- Clear explanations.
- Appropriate examples.
- Inclusive participation.
- Rapport building.
- Structured lesson progression.
- Relevant practice and reinforcement.

### Potentially Misleading Signals

| Signal | Why it can be misleading |
|---|---|
| Frequent questions | Questions may be repetitive or unrelated to understanding. |
| Frequent speaker changes | Transitions do not establish meaningful participation. |
| Long speaking duration | Extended explanations may be useful or ineffective. |
| Silence | Students may be thinking or completing exercises. |
| High audio volume | Loudness does not establish enthusiasm or teaching quality. |
| Encouraging words | Repeated praise may not represent constructive feedback. |
| Static video frames | Screen sharing may legitimately contain static content. |
| Missing homework | Homework may not be appropriate for every session. |

The assessment should interpret signals in context rather than treating their presence or absence as automatic evidence of quality.

## 6. Assessment Framework Design

The assessment framework was informed by supplied human feedback and exploratory research.

| Dimension | Weight |
|---|---:|
| Engagement and Inclusion | 25% |
| Rapport and Communication | 25% |
| Teaching Effectiveness | 20% |
| Lesson Structure | 15% |
| Learning Reinforcement | 5% |
| Technical Presentation | 10% |

The weights prioritise educational interaction, communication and teaching effectiveness.

These are provisional engineering decisions rather than empirically validated educational weights.

Technical presentation is included in the rubric, but automated media measurements currently remain supplementary rather than directly determining the final score.

## 7. AI Model Selection

Qwen 2.5 3B was selected as the initial language model.

The selection prioritised:

- Local inference.
- Compatibility with consumer hardware.
- Structured JSON response generation.
- Reduced dependence on external AI services.
- No paid inference API requirements.
- Practical experimentation within the challenge timeframe.

Ollama provides the local language model runtime.

Faster Whisper provides speech transcription.

The application separates the AI provider interface from application-level assessment logic to support future model replacement.

No custom model training or fine-tuning was performed.

## 8. Long Recording Processing

Processing an entire classroom transcript in one language model request creates context-length and reasoning challenges.

ClassCue therefore divides transcripts into approximately five-minute analysis windows with twenty-second overlap.

Each window is processed independently before whole-class assessment.

This approach provides:

- Reduced context pressure.
- Localised evidence extraction.
- Timestamp traceability.
- Progress reporting.
- Partial recovery when individual segments fail.
- More manageable inference requests.

Overlapping evidence is subsequently deduplicated.

The approach does not guarantee that every important long-range classroom interaction is captured.

## 9. Experimentation History

### Experiment 1: Direct Numerical Assessment

The initial approach requested numerical criterion scores and supporting evidence directly from the language model.

Observed problems included:

- Unsupported numerical scores.
- Missing evidence references.
- Inflated quality classifications.
- Insufficient assessment coverage.

An early Average-category transcript experiment completed nine analysis windows and produced eleven evidence items, but the final criterion coverage was zero because valid scoring references were unavailable.

This demonstrated that successful AI inference does not necessarily produce a usable assessment.

### Experiment 2: Evidence Reference Validation

Evidence identifiers and source-reference checks were introduced.

Unsupported references were rejected rather than accepted as valid justification.

This improved traceability but also exposed weaknesses in the model's ability to produce consistent evidence-linked assessments.

Some experiments consequently returned insufficient evidence instead of an unsupported classification.

### Experiment 3: Separate Evidence Extraction

Evidence extraction was separated from criterion assessment.

The model first identifies contextual observations from a transcript segment.

A subsequent assessment request evaluates those observations alongside the source transcript.

This reduced the number of competing responsibilities within a single inference request.

Evidence collection improved, although the distribution of evidence across assessment dimensions remained uneven.

### Experiment 4: Dimension-Aware Evidence Extraction

The extraction prompts were refined to consider all assessment dimensions rather than concentrating primarily on questions and reinforcement.

One Average-category transcript experiment produced thirty-eight evidence items.

However, the final assessment incorrectly classified the recording as Excellent with a score of 85.

This demonstrated that improved evidence quantity does not automatically produce accurate quality calibration.

### Experiment 5: Numerical Calibration

Additional prompt constraints were introduced to discourage inflated numerical scores and unsupported positive interpretations.

The small language model continued to demonstrate numerical anchoring and inconsistent calibration.

Prompt refinement alone was insufficient to resolve the problem reliably.

### Experiment 6: Behavioural Scoring

A behavioural assessment approach was explored using descriptive performance levels mapped to numerical scores.

Two development experiments produced the following results:

| Supplied category | Analysis windows | Evidence items | Criterion coverage | Predicted quality | Score |
|---|---:|---:|---:|---|---:|
| Average | 9/9 | 41 | 65% | Good | 75 |
| Excellent | 16/16 | 67 | 90% | Good | 75 |

Although the approach reduced the previously observed numerical inflation, both recordings received the same overall score.

The behavioural mapping therefore introduced an undesirable loss of differentiation.

The approach was removed from the active implementation.

The final implementation returned to direct AI-generated criterion scores with weighted aggregation and evidence validation.

The restored scoring approach requires additional end-to-end validation and calibration.

### Experiment 7: Non-Classroom Content

A short non-classroom video was used to investigate whether the assessment system could distinguish educational interaction from unrelated dialogue.

The experiment exposed false-positive classroom classifications.

Stricter evidence and relevance constraints were explored, but they also risked suppressing useful assessment output.

Reliable classroom relevance detection remains an unresolved limitation.

### Experiment 8: GPU Acceleration

Initial GPU transcription attempts encountered missing CUDA runtime libraries.

The required CUDA 12 cuBLAS and cuDNN dependencies were installed and configured through the Windows startup environment.

Successful GPU transcription inference was subsequently verified.

Ollama inference was also observed using the NVIDIA GPU.

The transcription service was updated to release model references after GPU transcription to reduce competition for available GPU memory.

The effectiveness of memory release across repeated full assessments requires further testing.

## 10. Evidence Verification

ClassCue validates whether referenced transcript cues exist.

Verified evidence includes:

- Source timestamps.
- Source transcript excerpts.
- Assessment dimension.
- Observation type.
- Contextual explanation.

The system rejects unsupported references and deduplicates overlapping observations.

Evidence verification establishes source traceability.

It does not establish that every AI interpretation is educationally correct.

Human review remains important.

## 11. Audio and Visual Analysis

Supplementary media analysis examines:

- Average audio level.
- Peak audio level.
- Quiet intervals.
- Potential audio clipping.
- Frame brightness.
- Potentially dark frames.
- Potentially blurry frames.
- Black frames.
- Static visual content.

These measurements are heuristic diagnostics.

They are not used as substitutes for contextual teaching assessment.

The application does not perform facial identity recognition or infer emotional states from facial appearance.

## 12. Final Design Decisions

The active implementation prioritises:

- Local AI processing.
- Modular architecture.
- Contextual assessment.
- Evidence-linked observations.
- Structured AI output.
- Configurable weighted scoring.
- Explicit handling of insufficient evidence.
- Recording preview.
- Processing transparency.
- Actionable reporting.
- Confidentiality of classroom material.

## 13. Evaluation Status

The development experiments demonstrate that the application can process recordings and generate structured assessments.

They also expose unresolved limitations in classification accuracy, score calibration and small-model reasoning.

No validated accuracy percentage is claimed.

A larger independently labelled dataset, blind testing and comparison against human reviewers would be necessary to establish reliable assessment performance.

## 14. Future Research

- Independent criterion-level AI evaluation.
- Larger language model comparisons.
- Multilingual transcript understanding.
- Teacher and student speaker attribution.
- Semantic video understanding.
- Classroom relevance detection.
- Evidence interpretation validation.
- Improved score calibration.
- Human reviewer agreement studies.
- Independent held-out evaluation.
- Performance benchmarking across different hardware.

## Conclusion

The primary research finding is that classroom quality cannot be reliably inferred from isolated behavioural counts.

Contextual reasoning and evidence traceability provide a more informative foundation, but model-generated interpretations still require calibration and human oversight.

ClassCue represents an exploratory implementation of this approach.
