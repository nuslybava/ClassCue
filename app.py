from classcue.domain.rubric import default_rubric

import hashlib
import shutil

from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import streamlit as st

from classcue.application.pipeline import (
    ClassroomPipeline,
    PipelineResult,
)
from classcue.domain.models import AnalysisProgress
from classcue.settings import settings
from classcue.infrastructure.downloader import RecordingDownloader


st.set_page_config(
    page_title="ClassCue | Classroom Intelligence",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)


DIMENSION_LABELS = {
    "engagement": "Engagement & Inclusion",
    "rapport": "Rapport & Communication",
    "teaching": "Teaching Effectiveness",
    "structure": "Lesson Structure",
    "reinforcement": "Learning Reinforcement",
    "technical": "Technical Presentation",
}


def load_theme() -> None:

    css_path = settings.assets_dir / "theme.css"

    if css_path.exists():

        st.markdown(
            f"<style>{css_path.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )


def initialize_state() -> None:

    defaults = {
        "page": "New assessment",
        "result": None,
        "workspace": None,
        "video_path": None,
        "transcript_path": None,
        "recording": None,
        "upload_signature": None,
        "seek_seconds": 0,
        "autoplay": False,
        "busy": False,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


def timestamp(seconds: float) -> str:

    total = max(0, int(seconds))

    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)

    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    return f"{minutes:02d}:{seconds:02d}"


def heading(
    eyebrow: str,
    title: str,
    subtitle: str,
) -> None:

    st.markdown(
        f"""
        <div class="cc-eyebrow">{eyebrow}</div>
        <div class="cc-heading">{title}</div>
        <div class="cc-subtitle">{subtitle}</div>
        """,
        unsafe_allow_html=True,
    )


def render_steps(current: int) -> None:

    labels = [
        "Recording",
        "Preview",
        "Assessment",
    ]

    steps = []

    for index, label in enumerate(labels):

        state = (
            "done" if index < current
            else "active" if index == current
            else ""
        )

        steps.append(
            f'<div class="cc-step {state}">'
            f'0{index + 1} / {label}</div>'
        )

    st.markdown(
        '<div class="cc-steps">'
        + "".join(steps)
        + "</div>",
        unsafe_allow_html=True,
    )


def clear_recording() -> None:

    workspace = st.session_state.workspace

    if workspace is not None:
        workspace.cleanup()

    st.session_state.workspace = None
    st.session_state.video_path = None
    st.session_state.transcript_path = None
    st.session_state.recording = None
    st.session_state.result = None
    st.session_state.upload_signature = None
    st.session_state.seek_seconds = 0
    st.session_state.autoplay = False


def upload_signature(video, transcript) -> str:

    digest = hashlib.sha256()

    for uploaded in (video, transcript):

        if uploaded is None:
            digest.update(b"none")
            continue

        digest.update(
            uploaded.name.encode("utf-8")
        )

        digest.update(uploaded.getbuffer())

    return digest.hexdigest()


def save_uploaded_file(uploaded, path: Path) -> None:

    uploaded.seek(0)

    with path.open("wb") as destination:

        shutil.copyfileobj(
            uploaded,
            destination,
            length=1024 * 1024,
        )

    uploaded.seek(0)


def prepare_recording(video, transcript) -> None:

    signature = upload_signature(
        video,
        transcript,
    )

    if signature == st.session_state.upload_signature:
        return

    clear_recording()

    workspace = TemporaryDirectory(
        prefix="classcue_session_"
    )

    st.session_state.workspace = workspace

    directory = Path(workspace.name)

    video_path = directory / Path(video.name).name

    transcript_path = None

    try:

        save_uploaded_file(
            video,
            video_path,
        )

        if transcript is not None:

            transcript_path = (
                directory
                / f"subtitles{Path(transcript.name).suffix}"
            )

            save_uploaded_file(
                transcript,
                transcript_path,
            )

        pipeline = ClassroomPipeline(settings)

        recording = pipeline.inspect_recording(
            video_path
        )

        st.session_state.video_path = video_path
        st.session_state.transcript_path = transcript_path
        st.session_state.recording = recording
        st.session_state.upload_signature = signature

    except Exception:

        clear_recording()
        raise


def navigate(page: str) -> None:

    st.session_state.page = page


def render_sidebar() -> None:

    with st.sidebar:

        st.markdown(
            """
            <div class="cc-brand">classcue.</div>
            <div class="cc-tagline">
                Every lesson. Better understood.
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.caption("WORKSPACE")

        st.button(
            "＋ New assessment",
            key="nav_upload",
            use_container_width=True,
            type=(
                "primary"
                if st.session_state.page == "New assessment"
                else "secondary"
            ),
            on_click=navigate,
            args=("New assessment",),
        )

        st.button(
            "Assessment review",
            key="nav_review",
            use_container_width=True,
            disabled=st.session_state.result is None,
            type=(
                "primary"
                if st.session_state.page == "Assessment review"
                else "secondary"
            ),
            on_click=navigate,
            args=("Assessment review",),
        )

        st.divider()

        st.caption("PROCESSING ENGINE")

        st.write("Local AI intelligence")

        st.caption(
            f"Model: {settings.ollama_model}"
        )

        st.caption(
            f"Transcription: Whisper {settings.whisper_model}"
        )

        with st.expander("Configuration"):

            st.write(
                f"Maximum upload: {settings.max_upload_mb} MB"
            )

            st.write(
                f"Analysis window: {settings.segment_duration}s"
            )

            st.write(
                f"Frame sampling: {settings.frame_interval}s"
            )

            st.write(
                f"Transcription device: {settings.whisper_device}"
            )

        st.markdown(
            """
            <div class="cc-privacy">
                <strong>Privacy by design</strong><br>
                Recordings are processed by the configured
                local assessment engine. Temporary files
                remain in the application workspace.
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.caption(
            f"ClassCue · Version {settings.version}"
        )


def run_assessment(comprehensive: bool) -> None:

    st.session_state.busy = True

    st.session_state.result = None

    started = perf_counter()

    try:

        with st.container(border=True):

            st.subheader("Analysing your classroom")

            st.caption(
                "Processing the recording and building "
                "source-linked teaching insights."
            )

            totals = st.empty()
            st.caption('Analysing recording. This may take a few minutes...')
            progress_bar = st.progress(0)
            detail_text = st.empty()
            stage_panel = st.empty()
            stages = [("Recording validation", 0, 5), ("Audio extraction", 5, 10),
                      ("Whisper transcription", 10, 35), ("Audio analysis", 35, 40),
                      ("Visual analysis", 40, 50), ("AI classroom analysis", 50, 85),
                      ("Final assessment", 85, 95), ("Results preparation", 95, 100)]

            def update_progress(progress: AnalysisProgress) -> None:
                percent = max(0.0, min(100.0, progress.percentage))
                with totals.container():
                    a, b = st.columns(2)
                    a.metric("Overall progress", f"{percent:.1f}%")
                    b.metric("Elapsed", timestamp(perf_counter() - started))
                progress_bar.progress(percent / 100)
                detail_text.write(progress.message)
                with stage_panel.container():
                    for index, (label, start, end) in enumerate(stages):
                        if not comprehensive and index in (3, 4):
                            st.caption(f"— {label} · Skipped by configuration")
                        elif percent >= end:
                            st.caption(f"✓ {label} · Stage passed")
                        elif start <= percent < end:
                            st.markdown(f"**● {label} · Processing**")
                            fraction = (percent - start) / (end - start)
                            st.progress(fraction)
                            st.caption(f"{fraction * 100:.1f}% of allocated stage progress")
                        else:
                            st.caption(f"○ {label} · Pending")
                    st.caption("Progress uses pipeline milestones, not a time estimate. Passed stages may contain warnings.")

            pipeline = ClassroomPipeline(settings)

            result = pipeline.run(
                video_path=st.session_state.video_path,
                transcript_path=st.session_state.transcript_path,
                analyze_media=comprehensive,
                on_progress=update_progress,
            )

            st.session_state.result = result

            st.session_state.seek_seconds = 0
            st.session_state.autoplay = False

            st.session_state.page = "Assessment review"

    except Exception as exc:

        st.error(
            f"Assessment could not be completed: {exc}"
        )

        return

    finally:

        st.session_state.busy = False

    st.rerun()


def render_upload():
    heading("", "Every lesson has a story.",
            "Upload a recording or provide a direct video URL.")
    render_steps(1 if st.session_state.recording else 0)
    main, aside = st.columns([2.2, 1], gap="large")
    with main:
        with st.container(border=True):
            source = st.radio("Recording source", ["Upload recording", "Recording URL"],
                              horizontal=True, key="recording_source", on_change=clear_recording)
            if source == "Upload recording":
                video = st.file_uploader("Classroom recording", type=list(settings.video_extensions),
                                         key="recording_upload", on_change=clear_recording)
                st.caption(f"Maximum size: {settings.max_upload_mb} MB")
                if st.button("Prepare recording preview", disabled=video is None, type="primary"):
                    try:
                        with st.spinner("Validating recording..."):
                            prepare_recording(video, None)
                        st.session_state["scroll_to_assessment"] = True
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            else:
                with st.form(
                    "recording_url_form",
                    clear_on_submit=False,
                    enter_to_submit=False,
                ):
                    url = st.text_input(
                        "Classroom recording URL",
                        placeholder="Paste your classroom recording link...",
                        key="recording_url",
                    )

                    import base64

                    youtube_data = base64.b64encode(
                        (settings.assets_dir / "youtube.svg").read_bytes()
                    ).decode("ascii")

                    drive_data = base64.b64encode(
                        (settings.assets_dir / "google_drive.png").read_bytes()
                    ).decode("ascii")

                    st.markdown(
                        f"""
                        <div style="display:flex;align-items:center;gap:20px;
                                    flex-wrap:wrap;margin:8px 0 12px;">
                            <span style="display:inline-flex;align-items:center;gap:6px;">
                                <img src="data:image/svg+xml;base64,{youtube_data}"
                                     width="20" height="20">
                                YouTube
                            </span>
                            <span style="display:inline-flex;align-items:center;gap:6px;">
                                <img src="data:image/png;base64,{drive_data}"
                                     width="20" height="20">
                                Google Drive
                            </span>
                            <span style="display:inline-flex;align-items:center;gap:6px;">
                                🌐 Direct URL
                            </span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    submitted = st.form_submit_button(
                        "Load recording",
                        type="primary",
                        use_container_width=True,
                    )

                if submitted and not url.strip():
                    st.warning("Please enter a recording URL.")

                if submitted and url.strip():
                    clear_recording()
                    workspace = TemporaryDirectory(prefix="classcue_session_")
                    status = st.empty()
                    st.caption('Downloading recording. This may take a while...')
                    bar = st.progress(0)
                    def download_progress(done, total):
                        status.caption(f"Downloaded {done / 1024**2:.1f} MB" +
                                       (f" / {total / 1024**2:.1f} MB" if total else " · Total unknown"))
                        if total:
                            bar.progress(min(1.0, done / total))
                    try:
                        path = RecordingDownloader(settings).download(url, Path(workspace.name), download_progress)
                        recording = ClassroomPipeline(settings).inspect_recording(path)
                        st.session_state.workspace = workspace
                        st.session_state.video_path = path
                        st.session_state.recording = recording
                        st.session_state["scroll_to_assessment"] = True
                        st.rerun()
                    except Exception as exc:
                        workspace.cleanup()
                        clear_recording()
                        st.error(str(exc))
        recording = st.session_state.recording
        if recording is not None:
            with st.container(border=True):
                st.subheader("Recording preview")
                st.video(str(st.session_state.video_path))
                a, b, c = st.columns(3)
                a.metric("Duration", timestamp(recording.duration))
                b.metric("Size", f"{recording.size_bytes / 1024**2:.1f} MB")
                c.metric("Resolution", f"{recording.width} × {recording.height}")
                st.caption("Speech transcription is automatic. No subtitle file is required.")
                if not recording.has_audio:
                    st.error("No audio stream detected.")
                mode = st.radio("Assessment mode", ["Comprehensive", "Transcript-first"])
                st.markdown(
                    '<div id="classcue-assessment-anchor"></div>',
                    unsafe_allow_html=True,
                )

                if st.session_state.pop("scroll_to_assessment", False):
                    import streamlit.components.v1 as components

                    components.html(
                        """
                        <script>
                        let attempts = 0;

                        const scrollTimer = setInterval(() => {
                            attempts++;

                            try {
                                const target =
                                    window.parent.document.getElementById(
                                        "classcue-assessment-anchor"
                                    );

                                if (target) {
                                    target.scrollIntoView({
                                        behavior: "smooth",
                                        block: "center"
                                    });

                                    clearInterval(scrollTimer);
                                }
                            } catch (error) {
                                clearInterval(scrollTimer);
                            }

                            if (attempts >= 20) {
                                clearInterval(scrollTimer);
                            }
                        }, 250);
                        </script>
                        """,
                        height=0,
                        scrolling=False,
                    )

                if st.button("Start classroom assessment", type="primary", use_container_width=True,
                             disabled=not recording.has_audio):
                    run_assessment(mode == "Comprehensive")
    with aside:
        with st.container(border=True):
            st.subheader("What you will receive")
            st.markdown("**Quality assessment** — weighted teaching criteria.\n\n**Evidence** — source-linked observations.\n\n**Lesson intelligence** — searchable dialogue and chapters.\n\n**Coaching** — actionable recommendations.")
        with st.container(border=True):
            st.subheader("Assessment framework")
            for label, weight in ((criterion.label, criterion.weight) for criterion in default_rubric().criteria):
                st.caption(f"{label} · {weight}%")
                st.progress(weight / 100)
            st.caption("Proposed rubric; missing evidence is not scored as failure.")


def seek_to(seconds: float) -> None:

    st.session_state.seek_seconds = int(seconds)
    st.session_state.autoplay = True


def render_overview(result: PipelineResult) -> None:

    assessment = result.assessment

    score = assessment.overall_score

    quality = (
        assessment.quality.value
        if assessment.quality
        else "Insufficient evidence"
    )

    first, second = st.columns(2)

    first.metric(
        "Classroom quality",
        quality,
    )

    second.metric(
        "Overall score",
        f"{score:.1f}/100"
        if score is not None
        else "Unavailable",
    )

    if score is None:
        st.warning("Classification withheld: the engine did not establish enough reliable evidence. This is not a Poor rating.")
        st.caption(f"Weighted criterion coverage: {assessment.coverage:.1f}% · Successful segments: {result.completed_segments}/{result.total_segments}")
    st.subheader("Assessment summary")

    st.write(assessment.summary)

    st.subheader("Quality dimensions")

    for item in assessment.dimensions:

        label = DIMENSION_LABELS.get(
            item.dimension.value,
            item.dimension.value,
        )

        left, right = st.columns([4, 1])

        left.markdown(f"**{label}**")

        right.write(
            f"{item.score:.0f}/100"
            if item.score is not None
            else "Not assessed"
        )

        if item.score is not None:

            st.progress(
                item.score / 100
            )

        st.caption(item.explanation)

    with st.expander("Coverage and limitations"):

        st.write(
            f"Criterion coverage: "
            f"{assessment.coverage:.1f}%"
        )

        st.write(
            f"Analysed segments: "
            f"{result.completed_segments}/"
            f"{result.total_segments}"
        )

        st.write(
            f"Transcript: {result.transcript_source}"
        )

        for limitation in assessment.limitations:

            st.write(f"• {limitation}")


def render_evidence(result: PipelineResult) -> None:

    st.subheader("Classroom evidence")
    st.caption("Select Watch to play the supporting moment in the recording.")

    evidence = result.assessment.evidence

    selected = st.selectbox(
        "Observation type",
        ["All", "Strengths", "Concerns", "Observations"],
    )

    mapping = {
        "Strengths": "strength",
        "Concerns": "concern",
        "Observations": "observation",
    }

    if selected != "All":

        evidence = [
            item for item in evidence
            if item.kind.value == mapping[selected]
        ]

    st.caption(
        f"{len(evidence)} observations"
    )

    for item in evidence:

        with st.container(border=True):

            left, right = st.columns([3, 1])

            left.caption(
                f"{item.kind.value.title()} · "
                f"{DIMENSION_LABELS[item.dimension.value]}"
            )

            right.button(
                f"▶ Watch {timestamp(item.start)}",
                key=f"evidence_{item.id}",
                on_click=seek_to,
                args=(item.start,),
                use_container_width=True,
            )

            st.markdown(f"**{item.title}**")

            st.write(item.observation)

            st.caption(item.reasoning)

            if item.quote:

                with st.expander("Original dialogue"):

                    st.text(item.quote)

                    st.caption(
                        "Source references verified. "
                        "AI interpretation requires review."
                    )


def render_summary(result: PipelineResult) -> None:

    lesson = result.assessment.lesson

    st.subheader(lesson.title)

    st.write(lesson.overview)

    if lesson.key_concepts:

        st.markdown("**Key concepts**")

        for concept in lesson.key_concepts:

            st.write(f"• {concept}")

    st.markdown("**Lesson sections**")

    for index, chapter in enumerate(lesson.chapters):

        with st.container(border=True):

            st.button(
                f"{timestamp(chapter.start)} · {chapter.title}",
                key=f"summary_chapter_{index}",
                on_click=seek_to,
                args=(chapter.start,),
                use_container_width=True,
            )

            st.write(chapter.summary)


def render_transcript(result: PipelineResult) -> None:
    st.info("Select a ▶ timestamp to play the recording from that moment.")

    query = st.text_input(
        "Search classroom dialogue",
        placeholder="Search transcript...",
    )

    transcript = [
        item for item in result.transcript
        if query.lower() in item.text.lower()
    ]

    st.caption(
        f"{len(transcript)} matching dialogue cues"
    )

    with st.container(height=500):

        for index, item in enumerate(transcript):

            time_column, dialogue = st.columns(
                [1, 4]
            )

            time_column.button(
                f"▶ {timestamp(item.start)}",
                key=f"transcript_{index}_{item.start}",
                on_click=seek_to,
                args=(item.start,),
            )

            if item.speaker:

                dialogue.caption(item.speaker)

            dialogue.text(item.text)


def render_coaching(result: PipelineResult) -> None:

    st.subheader("Teaching improvement plan")

    recommendations = (
        result.assessment.recommendations
    )

    if not recommendations:

        st.info(
            "No sufficiently source-linked coaching "
            "recommendations were generated."
        )

    for item in recommendations:

        with st.container(border=True):

            st.caption(
                f"{item.priority.upper()} PRIORITY"
                f" · {DIMENSION_LABELS[item.dimension.value]}"
            )

            st.markdown(f"**{item.title}**")

            st.write(item.action)


def render_media(result: PipelineResult) -> None:

    media = result.media_analysis

    st.subheader("Recording measurements")

    if media.audio:

        st.markdown("**Audio signal**")

        left, right = st.columns(2)

        left.metric(
            "Average audio level",
            f"{media.audio.average_volume_dbfs:.1f} dBFS",
        )

        right.metric(
            "Quiet audio windows",
            f"{media.audio.quiet_percentage:.1f}%",
        )

        st.caption(
            f"Near-maximum samples: "
            f"{media.audio.clipping_percentage:.4f}%"
        )

    if media.visual:

        st.markdown("**Visual measurements**")

        st.metric(
            "Sampled frames",
            media.visual.sampled_frames,
        )

        for label, value in [
            ("Dark frames", media.visual.dark_percentage),
            ("Bright frames", media.visual.bright_percentage),
            ("Potential blur", media.visual.blurry_percentage),
            ("Black frames", media.visual.black_percentage),
            ("Low visual change", media.visual.static_percentage),
        ]:

            st.caption(f"{label} · {value:.1f}%")

            st.progress(value / 100)

    if not media.audio and not media.visual:

        st.info(
            "Technical measurements were unavailable "
            "or skipped."
        )

    st.caption(
        "These measurements are contextual indicators "
        "and do not independently establish teaching quality."
    )


def render_review() -> None:

    result = st.session_state.result

    if result is None:

        st.info("Complete an assessment first.")
        return

    heading(
        "",
        "Classroom intelligence",
        "Review teaching quality, explore source evidence "
        "and discover opportunities for improvement.",
    )

    render_steps(2)

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Recording duration",
        timestamp(result.recording.duration),
    )

    second.metric(
        "Evidence observations",
        len(result.assessment.evidence),
    )

    third.metric(
        "Segments analysed",
        f"{result.completed_segments}/{result.total_segments}",
    )

    fourth.metric(
        "Processing time",
        timestamp(result.processing_seconds),
    )

    player, analysis = st.columns(
        [1.15, 1],
        gap="large",
    )

    with player:

        with st.container(border=True):

            st.markdown("**Classroom recording**")

            st.caption(result.recording.title)

            st.video(
                str(st.session_state.video_path),
                start_time=st.session_state.seek_seconds,
                autoplay=st.session_state.autoplay,
            )

            st.session_state.autoplay = False

            st.divider()

            st.markdown("**Lesson navigation**")
            st.caption("Select a chapter to jump to its starting point.")
            st.caption(f"Selected playback position: {timestamp(st.session_state.seek_seconds)}")

            for index, chapter in enumerate(
                result.assessment.lesson.chapters
            ):

                st.button(
                    f"▶ {timestamp(chapter.start)}"
                    f"  ·  {chapter.title}",
                    key=f"player_chapter_{index}",
                    on_click=seek_to,
                    args=(chapter.start,),
                    use_container_width=True,
                )

    with analysis:

        views = {
            "Overview": render_overview,
            "Evidence": render_evidence,
            "Transcript": render_transcript,
            "Summary": render_summary,
            "Coaching": render_coaching,
            "Media": render_media,
        }
        selected = st.radio("Assessment workspace", [*views, "Reports"],
                            horizontal=True, key="review_section", label_visibility="collapsed")
        if selected == "Reports":
            st.subheader("Reports and exports")
            from classcue.presentation.pdf_report import PDFReportGenerator

            try:
                pdf_bytes = PDFReportGenerator().generate(result)
                st.download_button(
                    label='Download PDF Report',
                    data=pdf_bytes,
                    file_name='classcue_assessment.pdf',
                    mime='application/pdf',
                    key='download_pdf_report',
                )
            except Exception as exc:
                st.error(f'Unable to generate PDF report: {exc}')

            st.download_button("Download assessment JSON", result.assessment.model_dump_json(indent=2),
                               file_name="classcue_assessment.json", mime="application/json")
        else:
            views[selected](result)


def main() -> None:

    initialize_state()
    load_theme()
    render_sidebar()

    if st.session_state.page == "Assessment review":

        render_review()

    else:

        render_upload()

    st.markdown(
        """
        <div class="cc-footer">
            ClassCue · Classroom Intelligence Platform
            <br>
            AI-assisted assessment for human review.
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
