
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


class PDFReportGenerator:
    GREEN = colors.HexColor("#165C3B")
    LIGHT_GREEN = colors.HexColor("#F0F6F2")
    DARK = colors.HexColor("#17251E")
    GREY = colors.HexColor("#647067")

    DIMENSIONS = {
        "engagement": "Engagement & Inclusion",
        "rapport": "Rapport & Communication",
        "teaching": "Teaching Effectiveness",
        "structure": "Lesson Structure",
        "reinforcement": "Learning Reinforcement",
        "technical": "Technical Presentation",
    }

    def __init__(self):
        self.styles = getSampleStyleSheet()

        self.styles.add(ParagraphStyle(
            name="CCBrand",
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=30,
            textColor=self.GREEN,
        ))

        self.styles.add(ParagraphStyle(
            name="CCHeading",
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            textColor=self.GREEN,
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True,
        ))

        self.styles.add(ParagraphStyle(
            name="CCBody",
            fontName="Helvetica",
            fontSize=10,
            leading=15,
            textColor=self.DARK,
            alignment=TA_LEFT,
            spaceAfter=6,
            splitLongWords=True,
        ))

        self.styles.add(ParagraphStyle(
            name="CCSmall",
            fontName="Helvetica",
            fontSize=8,
            leading=12,
            textColor=self.GREY,
            spaceAfter=5,
        ))

    @staticmethod
    def _value(value):
        return getattr(value, "value", value)

    @staticmethod
    def _timestamp(seconds):
        seconds = max(0, int(seconds))
        hours, remaining = divmod(seconds, 3600)
        minutes, seconds = divmod(remaining, 60)

        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    @staticmethod
    def _safe(value):
        return escape(str(value if value is not None else ""))

    def _paragraph(self, value, style="CCBody"):
        return Paragraph(self._safe(value), self.styles[style])

    def _heading(self, story, title):
        story.append(self._paragraph(title, "CCHeading"))

    def _field(self, story, label, value):
        story.append(Paragraph(
            f"<b>{self._safe(label)}:</b> "
            f"{self._safe(value)}",
            self.styles["CCBody"],
        ))

    def _dimension(self, value):
        key = str(self._value(value)).lower()
        return self.DIMENSIONS.get(key, key.title())

    def _score(self, value):
        if value is None:
            return "Not assessed"

        return f"{value:.1f}/100"

    def _footer(self, canvas, document):
        canvas.saveState()

        width, _ = A4

        canvas.setStrokeColor(self.GREEN)
        canvas.line(18 * mm, 17 * mm, width - 18 * mm, 17 * mm)

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(self.GREY)

        canvas.drawString(
            18 * mm,
            12 * mm,
            "ClassCue | Confidential assessment",
        )

        canvas.drawRightString(
            width - 18 * mm,
            12 * mm,
            f"Page {document.page}",
        )

        canvas.restoreState()

    def generate(self, result) -> bytes:
        buffer = BytesIO()

        assessment = result.assessment
        recording = result.recording

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=23 * mm,
            title="ClassCue - Classroom Quality Report",
            author="ClassCue",
        )

        story = []

        story.append(self._paragraph("ClassCue", "CCBrand"))
        story.append(self._paragraph(
            "Every lesson. Better understood.",
            "CCSmall",
        ))

        story.append(Spacer(1, 8 * mm))

        self._heading(story, "Classroom Quality Assessment")

        self._field(story, "Recording", recording.title)
        self._field(
            story,
            "Duration",
            self._timestamp(recording.duration),
        )

        self._field(
            story,
            "Resolution",
            f"{recording.width} x {recording.height}",
        )

        quality = (
            self._value(assessment.quality)
            if assessment.quality is not None
            else "Insufficient evidence"
        )

        self._field(story, "Classification", quality)

        self._field(
            story,
            "Overall score",
            self._score(assessment.overall_score),
        )

        self._field(
            story,
            "Weighted criterion coverage",
            f"{assessment.coverage:.1f}%",
        )

        self._field(
            story,
            "Successful segments",
            f"{result.completed_segments}/{result.total_segments}",
        )

        self._field(
            story,
            "Processing time",
            self._timestamp(result.processing_seconds),
        )

        self._heading(story, "Executive Summary")
        story.append(self._paragraph(assessment.summary))

        self._heading(story, "Quality Breakdown")

        rows = [[
            self._paragraph("Assessment dimension"),
            self._paragraph("Score"),
        ]]

        for dimension in assessment.dimensions:
            rows.append([
                self._paragraph(
                    self._dimension(dimension.dimension)
                ),
                self._paragraph(
                    self._score(dimension.score)
                ),
            ])

        table = Table(
            rows,
            colWidths=[115 * mm, 59 * mm],
            repeatRows=1,
        )

        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.LIGHT_GREEN),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, self.LIGHT_GREEN]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LINEBELOW", (0, 0), (-1, 0), 1, self.GREEN),
        ]))

        story.append(table)

        self._heading(story, "Dimension Analysis")

        for dimension in assessment.dimensions:
            self._field(
                story,
                self._dimension(dimension.dimension),
                self._score(dimension.score),
            )

            story.append(
                self._paragraph(dimension.explanation)
            )

        for kind, heading in [
            ("strength", "Key Strengths"),
            ("concern", "Areas of Concern"),
            ("observation", "Additional Observations"),
        ]:
            self._heading(story, heading)

            items = [
                item for item in assessment.evidence
                if str(self._value(item.kind)).lower() == kind
            ]

            if not items:
                story.append(self._paragraph(
                    "No source-linked observations "
                    "were generated for this category."
                ))

            for item in items:
                timestamp = (
                    f"{self._timestamp(item.start)} - "
                    f"{self._timestamp(item.end)}"
                )

                self._field(story, timestamp, item.title)

                self._field(
                    story,
                    "Dimension",
                    self._dimension(item.dimension),
                )

                story.append(
                    self._paragraph(item.observation)
                )

                self._field(
                    story,
                    "Reasoning",
                    item.reasoning,
                )

                if item.quote:
                    self._field(
                        story,
                        "Transcript evidence",
                        item.quote,
                    )

                self._field(
                    story,
                    "Source reference",
                    "Located" if item.verified else "Unverified",
                )

                story.append(Spacer(1, 3 * mm))

        self._heading(story, "Coaching Recommendations")

        if not assessment.recommendations:
            story.append(self._paragraph(
                "No sufficiently source-linked coaching "
                "recommendations were generated."
            ))

        for item in assessment.recommendations:
            self._field(story, item.priority.title(), item.title)
            story.append(self._paragraph(item.action))

        self._heading(story, "Lesson Summary")

        self._field(story, "Topic", assessment.lesson.title)

        story.append(
            self._paragraph(assessment.lesson.overview)
        )

        self._heading(story, "Learning Objectives")

        for objective in assessment.lesson.learning_objectives:
            story.append(self._paragraph("- " + objective))

        if not assessment.lesson.learning_objectives:
            story.append(self._paragraph("Not identified."))

        self._heading(story, "Key Concepts")

        for concept in assessment.lesson.key_concepts:
            story.append(self._paragraph("- " + concept))

        if not assessment.lesson.key_concepts:
            story.append(self._paragraph("Not identified."))

        self._heading(story, "Lesson Chapters")

        for chapter in assessment.lesson.chapters:
            self._field(
                story,
                self._timestamp(chapter.start),
                chapter.title,
            )

            story.append(self._paragraph(chapter.summary))

            for point in chapter.key_points:
                story.append(self._paragraph("- " + point))

        self._heading(story, "Audio and Visual Analysis")

        media = result.media_analysis

        if media is None:
            story.append(self._paragraph(
                "Media measurements unavailable."
            ))
        else:
            audio = media.audio
            visual = media.visual

            if audio is not None:
                self._field(
                    story, "Average audio level",
                    f"{audio.average_volume_dbfs} dBFS",
                )
                self._field(
                    story, "Peak audio level",
                    f"{audio.peak_volume_dbfs} dBFS",
                )
                self._field(
                    story, "Quiet audio",
                    f"{audio.quiet_percentage}%",
                )
                self._field(
                    story, "Audio clipping",
                    f"{audio.clipping_percentage}%",
                )

            if visual is not None:
                self._field(
                    story, "Sampled frames",
                    visual.sampled_frames,
                )
                self._field(
                    story, "Dark frames",
                    f"{visual.dark_percentage}%",
                )
                self._field(
                    story, "Bright frames",
                    f"{visual.bright_percentage}%",
                )
                self._field(
                    story, "Potentially blurry frames",
                    f"{visual.blurry_percentage}%",
                )
                self._field(
                    story, "Black frames",
                    f"{visual.black_percentage}%",
                )
                self._field(
                    story, "Static frame comparisons",
                    f"{visual.static_percentage}%",
                )

            for item in media.observations:
                self._field(
                    story,
                    self._timestamp(item.start),
                    item.description,
                )

        self._heading(story, "Assessment Limitations")

        limitations = list(assessment.limitations)

        if media is not None:
            limitations.extend(media.limitations)

        limitations.extend([
            "This report is generated using AI-assisted analysis "
            "and should be reviewed by a qualified human reviewer.",

            "A located transcript reference does not independently "
            "guarantee that the AI interpretation is correct.",

            "Audio and visual measurements are supplementary "
            "observations and are not directly included in "
            "the overall quality score.",
        ])

        for limitation in dict.fromkeys(limitations):
            story.append(self._paragraph("- " + limitation))

        document.build(
            story,
            onFirstPage=self._footer,
            onLaterPages=self._footer,
        )

        pdf_bytes = buffer.getvalue()
        buffer.close()

        return pdf_bytes
