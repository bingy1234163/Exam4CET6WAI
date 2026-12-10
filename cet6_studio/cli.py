"""Command-line interface for Exam4CET6WAI."""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from cet6_studio.downloader import download_source, list_sources
from cet6_studio.generator import generate_exam
from cet6_studio.metrics import assess_exam, load_baseline
from cet6_studio.normalizer import extract_cetpath_corpus_benchmark
from cet6_studio.skill_enhancer import enhance_skill_from_assessments, generate_skill_from_baseline


DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_NORMALIZED_DIR = Path("data/normalized")
DEFAULT_BASELINE_PATH = Path("benchmarks/cet6_baseline.json")
DEFAULT_SKILL_PATH = Path("skills/cet6-exam-generator/SKILL.md")


def _print_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cet6",
        description="Exam4CET6WAI: Download past CET-6 exams, generate mock exams, assess quality metrics, and enhance generation skills.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # sources
    sub.add_parser("sources", help="List available public CET-6 past-exam sources.")

    # download
    p_dl = sub.add_parser("download", help="Download real past CET-6 exams locally (gitignored).")
    p_dl.add_argument(
        "--source",
        default="cetpath",
        choices=["cetpath", "english-past-papers", "cet6-2025-2026"],
        help="Past-exam source to download (default: cetpath).",
    )
    p_dl.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    p_dl.add_argument("--include-audio", action="store_true", help="Also download listening audio tarball (large).")
    p_dl.add_argument("--include-dict", action="store_true", help="Also download offline dictionary tarball.")
    p_dl.add_argument("--force", action="store_true", help="Re-download even if files already exist.")

    # benchmark
    p_bm = sub.add_parser("benchmark", help="Normalize downloaded CET-6 papers and extract corpus baseline stats.")
    p_bm.add_argument("--extracted-dir", type=Path, default=DEFAULT_RAW_DIR / "cetpath/extracted")
    p_bm.add_argument("--normalized-dir", type=Path, default=DEFAULT_NORMALIZED_DIR)
    p_bm.add_argument("--output", type=Path, default=DEFAULT_BASELINE_PATH)

    # init-skill
    p_is = sub.add_parser("init-skill", help="Generate/re-calibrate SKILL.md from the corpus baseline.")
    p_is.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE_PATH)
    p_is.add_argument("--skill", type=Path, default=DEFAULT_SKILL_PATH)
    p_is.add_argument("--version", default="1.0.0")

    # generate
    p_gen = sub.add_parser("generate", help="Generate an original CET-6 mock exam using SKILL.md.")
    p_gen.add_argument("--mode", default="auto", choices=["auto", "llm", "offline"])
    p_gen.add_argument("--skill", type=Path, default=DEFAULT_SKILL_PATH)
    p_gen.add_argument("--topic", default="Digital Transformation & Sustainable Urban Living")
    p_gen.add_argument("--exam-id", default=None)
    p_gen.add_argument("--model", default=None)
    p_gen.add_argument("--output", type=Path, default=Path("examples/sample_generated_exam.json"))

    # assess
    p_as = sub.add_parser("assess", help="Assess a CET-6 exam across 5 weighted quality dimensions.")
    p_as.add_argument("--exam", type=Path, required=True, help="Path to exam JSON file.")
    p_as.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE_PATH)
    p_as.add_argument("--corpus-dir", type=Path, default=DEFAULT_NORMALIZED_DIR)
    p_as.add_argument("--output", type=Path, default=None, help="Optional path to save assessment JSON.")

    # enhance-skill
    p_en = sub.add_parser("enhance-skill", help="Diagnose weak metrics from assessment report(s) and enhance SKILL.md.")
    p_en.add_argument("--reports", type=Path, nargs="+", required=True, help="One or more assessment report JSON paths.")
    p_en.add_argument("--skill", type=Path, default=DEFAULT_SKILL_PATH)
    p_en.add_argument("--use-llm", action="store_true", help="Also ask configured LLM to synthesize extra rules.")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "sources":
        _print_json(list_sources())
        return 0

    if args.command == "download":
        res = download_source(
            source=args.source,
            raw_dir=args.raw_dir,
            include_audio=args.include_audio,
            include_dict=args.include_dict,
            force=args.force,
        )
        _print_json(res)
        return 0

    if args.command == "benchmark":
        baseline = extract_cetpath_corpus_benchmark(
            cetpath_extracted_dir=args.extracted_dir,
            normalized_out_dir=args.normalized_dir,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")
        _print_json({"status": "ok", "output": str(args.output), "corpus": baseline["corpus"]})
        return 0

    if args.command == "init-skill":
        baseline = load_baseline(args.baseline)
        path = generate_skill_from_baseline(baseline=baseline, skill_path=args.skill, version=args.version)
        _print_json({"status": "ok", "skill_path": str(path), "version": args.version})
        return 0

    if args.command == "generate":
        exam = generate_exam(
            mode=args.mode,
            skill_path=args.skill,
            topic=args.topic,
            exam_id=args.exam_id,
            model=args.model,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(exam, ensure_ascii=False, indent=2), encoding="utf-8")
        _print_json({"status": "ok", "exam_id": exam["id"], "mode": exam["metadata"]["generator_mode"], "output": str(args.output)})
        return 0

    if args.command == "assess":
        exam = json.loads(args.exam.read_text(encoding="utf-8"))
        baseline = load_baseline(args.baseline)
        corpus_dir = args.corpus_dir if args.corpus_dir.exists() else None
        report = assess_exam(exam, baseline=baseline, normalized_corpus_dir=corpus_dir)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        _print_json(report)
        return 0 if report["passed"] else 2

    if args.command == "enhance-skill":
        reports = [json.loads(p.read_text(encoding="utf-8")) for p in args.reports]
        res = enhance_skill_from_assessments(reports=reports, skill_path=args.skill, use_llm=args.use_llm)
        _print_json(res)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
