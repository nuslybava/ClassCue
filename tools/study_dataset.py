import argparse
import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean

from classcue.infrastructure.transcription import SubtitleReader


class DatasetResearcher:

    QUESTION_PATTERN = re.compile(
        r"\b(what|why|how|when|where|which|who|"
        r"can you|could you|do you|did you|"
        r"would you|is it|are you)\b",
        re.IGNORECASE,
    )

    SIGNAL_PATTERNS = {
        "encouragement": (
            r"\b(well done|very good|excellent|"
            r"good job|great job|nice work|"
            r"good try|well played)\b"
        ),
        "understanding_checks": (
            r"\b(do you understand|is that clear|"
            r"any doubts|any questions|"
            r"can you explain|did you understand)\b"
        ),
        "welcoming": (
            r"\b(welcome|good morning|good evening|"
            r"hello everyone|how are you)\b"
        ),
        "explanation": (
            r"\b(because|for example|that means|"
            r"the reason|let me explain|"
            r"let me show|in other words)\b"
        ),
        "practice": (
            r"\b(try again|your turn|practice|"
            r"exercise|solve|try this|puzzle)\b"
        ),
        "reinforcement": (
            r"\b(homework|assignment|revision|"
            r"recap|remember|next class|"
            r"what we learned)\b"
        ),
        "supportive_correction": (
            r"\b(no problem|don't worry|"
            r"take your time|almost correct|"
            r"let us try|let's try again)\b"
        ),
    }

    def __init__(self):
        self._reader = SubtitleReader()

    def analyze(self, path: Path) -> dict:
        segments = self._reader.read(path)

        words = sum(
            len(segment.text.split())
            for segment in segments
        )

        duration = max(
            segment.end for segment in segments
        )

        minutes = max(duration / 60, 0.01)

        speakers = Counter(
            segment.speaker
            for segment in segments
            if segment.speaker
        )

        questions = sum(
            bool(
                "?" in segment.text
                or self.QUESTION_PATTERN.search(
                    segment.text
                )
            )
            for segment in segments
        )

        signals = {}

        for name, pattern in self.SIGNAL_PATTERNS.items():
            count = sum(
                len(
                    re.findall(
                        pattern,
                        segment.text,
                        re.IGNORECASE,
                    )
                )
                for segment in segments
            )

            signals[name] = {
                "count": count,
                "per_10_minutes": round(
                    count / minutes * 10, 2
                ),
            }

        speaker_changes = 0

        for previous, current in zip(
            segments, segments[1:]
        ):
            if (
                previous.speaker
                and current.speaker
                and previous.speaker != current.speaker
            ):
                speaker_changes += 1

        return {
            "file": path.name,
            "category": path.parent.name,
            "transcript_end_minutes": round(minutes, 2),
            "dialogue_cues": len(segments),
            "word_count": words,
            "identified_speakers": len(speakers),
            "speaker_changes": speaker_changes,
            "speaker_changes_per_10_minutes": round(
                speaker_changes / minutes * 10, 2
            ),
            "question_cues": questions,
            "questions_per_10_minutes": round(
                questions / minutes * 10, 2
            ),
            "signals": signals,
        }

    @staticmethod
    def summarize_categories(results: list[dict]) -> dict:
        categories = {}

        for result in results:
            category = result["category"]
            categories.setdefault(category, []).append(result)

        summary = {}

        for category, items in categories.items():
            summary[category] = {
                "recordings": len(items),
                "average_questions_per_10_minutes": round(
                    mean(
                        item["questions_per_10_minutes"]
                        for item in items
                    ),
                    2,
                ),
                "average_speaker_changes_per_10_minutes": round(
                    mean(
                        item["speaker_changes_per_10_minutes"]
                        for item in items
                    ),
                    2,
                ),
                "average_signals_per_10_minutes": {
                    signal: round(
                        mean(
                            item["signals"][signal][
                                "per_10_minutes"
                            ]
                            for item in items
                        ),
                        2,
                    )
                    for signal in items[0]["signals"]
                },
            }

        return summary


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "dataset",
        type=Path,
        help="Root directory containing classroom datasets",
    )

    args = parser.parse_args()

    if not args.dataset.is_dir():
        raise SystemExit("Dataset directory not found.")

    files = sorted(args.dataset.rglob("*.vtt"))

    if not files:
        raise SystemExit("No VTT files found.")

    researcher = DatasetResearcher()

    results = []
    failures = []

    print(f"Found {len(files)} transcript files.\n")

    for index, path in enumerate(files, start=1):
        print(
            f"[{index}/{len(files)}] "
            f"{path.parent.name}: {path.name}",
            flush=True,
        )

        try:
            results.append(researcher.analyze(path))

        except Exception as exc:
            failures.append({
                "file": path.name,
                "error": type(exc).__name__,
            })

    summary = researcher.summarize_categories(results)

    report = {
        "total_files": len(files),
        "successful": len(results),
        "failed": len(failures),
        "recordings": results,
        "category_summary": summary,
        "failures": failures,
        "limitations": [
            "Keyword matches are exploratory signals.",
            "Speaker labels do not establish speaker roles.",
            "Question frequency does not establish quality.",
            "Transcript end may differ from video duration.",
            "English patterns may miss other languages.",
            "No audio or visual quality is assessed.",
        ],
    }

    output = Path("private/dataset_study")

    output.mkdir(parents=True, exist_ok=True)

    report_path = output / "research_report.json"

    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nCATEGORY COMPARISON\n")

    print(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False,
        )
    )

    print(f"\nSuccessful: {len(results)}/{len(files)}")
    print(f"Failed: {len(failures)}")
    print(f"Report saved: {report_path}")


if __name__ == "__main__":
    main()