"""Normalize downloaded CET-6 past exams and extract statistical corpus benchmarks.

Only aggregate statistical baselines (never copyrighted exam prose) are written to
benchmarks/cet6_baseline.json.
"""

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_SENT_RE = re.compile(r"[.!?]+")
_ZH_RE = re.compile(r"[\u4e00-\u9fff]")


def tokenize_english(text: str) -> List[str]:
    return _WORD_RE.findall(text)


def count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = re.findall(r"[aeiouy]{1,2}", w)
    return max(1, len(groups))


def flesch_kincaid_grade(text: str) -> float:
    words = tokenize_english(text)
    if not words:
        return 0.0
    sentences = [s for s in _SENT_RE.split(text) if tokenize_english(s)]
    sent_count = max(1, len(sentences))
    syllables = sum(count_syllables(w) for w in words)
    return round(0.39 * (len(words) / sent_count) + 11.8 * (syllables / len(words)) - 15.59, 2)


def lexical_diversity(text: str) -> float:
    words = [w.lower() for w in tokenize_english(text)]
    if not words:
        return 0.0
    return round(len(set(words)) / len(words), 4)


def avg_sentence_length(text: str) -> float:
    words = tokenize_english(text)
    sentences = [s for s in _SENT_RE.split(text) if tokenize_english(s)]
    if not words or not sentences:
        return 0.0
    return round(len(words) / len(sentences), 2)


def count_chinese_chars(text: str) -> int:
    return len(_ZH_RE.findall(text))


def reconstruct_text_from_words_json(words_json: Dict[str, Any]) -> str:
    """Reconstruct readable plain text from CETPath's *.words.json word-box format."""
    page_texts: List[str] = []
    for page in words_json.get("pages", []):
        lines: Dict[int, List[str]] = {}
        for entry in page.get("w", []):
            if len(entry) >= 6:
                token = str(entry[0])
                line_id = int(entry[5])
                lines.setdefault(line_id, []).append(token)
        ordered = [" ".join(lines[k]) for k in sorted(lines.keys())]
        page_texts.append("\n".join(ordered))
    return "\n\n".join(page_texts)


def _split_part_sections(full_text: str) -> Dict[str, str]:
    """Slice reconstructed CET-6 paper text into major sections (handles both punctuated and words.json text)."""
    markers = [
        ("writing", r"Part\s+I\s+Writing"),
        ("listening", r"Part\s+II\s+Listening\s+Comprehension"),
        (
            "reading_a",
            r"Directions\s*:?\s*In\s+this\s+section,?\s+there\s+is\s+a\s+passage\s+with\s+ten\s+blanks",
        ),
        (
            "reading_b",
            r"Directions\s*:?\s*In\s+this\s+section,?\s+you\s+are\s+going\s+to\s+read\s+a\s+passage\s+with\s+ten\s+statements",
        ),
        (
            "reading_c",
            r"Directions\s*:?\s*There\s+are\s+(?:2\s+)?passages\s+in\s+this\s+section",
        ),
        ("translation", r"Part\s+IV\s+Translation"),
    ]
    positions: List[Tuple[int, str]] = []
    for key, pat in markers:
        m = re.search(pat, full_text, re.IGNORECASE)
        if m:
            positions.append((m.start(), key))
    positions.sort()
    result: Dict[str, str] = {}
    for idx, (start, key) in enumerate(positions):
        end = positions[idx + 1][0] if idx + 1 < len(positions) else len(full_text)
        result[key] = full_text[start:end].strip()
    return result


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(float(sorted_vals[int(k)]), 2)
    return round(float(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)), 2)


def _summarize(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"count": 0, "mean": 0.0, "p10": 0.0, "p50": 0.0, "p90": 0.0}
    s = sorted(values)
    return {
        "count": len(s),
        "mean": round(sum(s) / len(s), 2),
        "p10": _percentile(s, 0.10),
        "p50": _percentile(s, 0.50),
        "p90": _percentile(s, 0.90),
    }


def extract_cetpath_corpus_benchmark(
    cetpath_extracted_dir: Path,
    normalized_out_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Analyze all CET-6 papers in CETPath extracted directory and compute corpus baselines.

    If normalized_out_dir is given, also writes per-paper normalized metadata JSON there
    (kept under gitignored data/normalized/).
    """
    papers_dir = cetpath_extracted_dir / "papers"
    if not papers_dir.exists():
        raise FileNotFoundError(f"CETPath papers directory not found: {papers_dir}")

    cet6_files = sorted(papers_dir.glob("cet6-*.json"))
    if not cet6_files:
        raise FileNotFoundError(f"No cet6-*.json files found in {papers_dir}")

    if normalized_out_dir is not None:
        normalized_out_dir.mkdir(parents=True, exist_ok=True)

    listening_ans: Counter = Counter()
    reading_c_ans: Counter = Counter()
    listening_q_counts: List[float] = []
    reading_a_q_counts: List[float] = []
    reading_b_q_counts: List[float] = []
    reading_c_q_counts: List[float] = []

    reading_a_words: List[float] = []
    reading_b_words: List[float] = []
    reading_c_words: List[float] = []
    reading_c_fk: List[float] = []
    reading_c_sent_len: List[float] = []
    reading_c_ttr: List[float] = []
    reading_c_complex_ratio: List[float] = []
    translation_zh_chars: List[float] = []
    years: List[int] = []

    for fpath in cet6_files:
        paper = json.loads(fpath.read_text(encoding="utf-8"))
        if paper.get("year"):
            years.append(int(paper["year"]))

        sec_by_id = {s.get("id"): s for s in paper.get("sections", [])}

        # Question counts & answer-key distribution
        ls = sec_by_id.get("listening", {})
        lq = [q for g in ls.get("groups", []) for q in g.get("questions", [])]
        if lq:
            listening_q_counts.append(float(len(lq)))
            for q in lq:
                ans = str(q.get("answer", "")).strip().upper()
                if ans in ("A", "B", "C", "D"):
                    listening_ans[ans] += 1

        ra = sec_by_id.get("reading-a", {})
        raq = [q for g in ra.get("groups", []) for q in g.get("questions", [])]
        if raq:
            reading_a_q_counts.append(float(len(raq)))

        rb = sec_by_id.get("reading-b", {})
        rbq = [q for g in rb.get("groups", []) for q in g.get("questions", [])]
        if rbq:
            reading_b_q_counts.append(float(len(rbq)))

        rc = sec_by_id.get("reading-c", {})
        rcq = [q for g in rc.get("groups", []) for q in g.get("questions", [])]
        if rcq:
            reading_c_q_counts.append(float(len(rcq)))
            for q in rcq:
                ans = str(q.get("answer", "")).strip().upper()
                if ans in ("A", "B", "C", "D"):
                    reading_c_ans[ans] += 1

        # Reconstruct text from words.json if present
        words_rel = (paper.get("pdf") or {}).get("words")
        sliced: Dict[str, str] = {}
        if words_rel:
            words_path = cetpath_extracted_dir / words_rel.lstrip("/")
            if words_path.exists():
                wdata = json.loads(words_path.read_text(encoding="utf-8"))
                full_text = reconstruct_text_from_words_json(wdata)
                sliced = _split_part_sections(full_text)

                if "reading_a" in sliced:
                    wc = len(tokenize_english(sliced["reading_a"]))
                    if 150 <= wc <= 700:
                        reading_a_words.append(float(wc))
                if "reading_b" in sliced:
                    wc = len(tokenize_english(sliced["reading_b"]))
                    if 600 <= wc <= 2500:
                        reading_b_words.append(float(wc))
                if "reading_c" in sliced:
                    txt = sliced["reading_c"]
                    toks = tokenize_english(txt)
                    wc = len(toks)
                    if 600 <= wc <= 2600:
                        reading_c_words.append(float(wc))
                        if "." in txt or "?" in txt or "!" in txt:
                            fk = flesch_kincaid_grade(txt)
                            if 5.0 <= fk <= 18.0:
                                reading_c_fk.append(fk)
                            sl = avg_sentence_length(txt)
                            if 8.0 <= sl <= 35.0:
                                reading_c_sent_len.append(sl)
                        ttr = lexical_diversity(txt)
                        if 0.2 <= ttr <= 0.85:
                            reading_c_ttr.append(ttr)
                        cx = round(sum(1 for w in toks if count_syllables(w) >= 3) / max(1, wc), 4)
                        reading_c_complex_ratio.append(cx)
                if "translation" in sliced:
                    zh_cnt = count_chinese_chars(sliced["translation"])
                    if 80 <= zh_cnt <= 450:
                        translation_zh_chars.append(float(zh_cnt))

        if normalized_out_dir is not None:
            norm_record = {
                "id": paper.get("id"),
                "title": paper.get("title"),
                "year": paper.get("year"),
                "month": paper.get("month"),
                "set": paper.get("set"),
                "question_counts": {
                    "listening": len(lq),
                    "reading_a": len(raq),
                    "reading_b": len(rbq),
                    "reading_c": len(rcq),
                },
                "section_text_lengths": {k: len(v) for k, v in sliced.items()},
                "sections_text": sliced,
            }
            (normalized_out_dir / f"{paper.get('id', fpath.stem)}.json").write_text(
                json.dumps(norm_record, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def _dist_pct(counter: Counter) -> Dict[str, float]:
        tot = sum(counter.values())
        if not tot:
            return {"A": 0.25, "B": 0.25, "C": 0.25, "D": 0.25}
        return {k: round(counter.get(k, 0) / tot, 4) for k in ("A", "B", "C", "D")}

    return {
        "corpus": {
            "source": "luohui1/CETPath (data-v1)",
            "paper_count": len(cet6_files),
            "year_range": [min(years), max(years)] if years else [],
            "note": "Aggregate statistical metrics only; no copyrighted exam prose is included.",
        },
        "question_counts": {
            "listening": _summarize(listening_q_counts),
            "reading_a": _summarize(reading_a_q_counts),
            "reading_b": _summarize(reading_b_q_counts),
            "reading_c": _summarize(reading_c_q_counts),
        },
        "answer_key_distribution": {
            "listening_mcq": _dist_pct(listening_ans),
            "reading_c_mcq": _dist_pct(reading_c_ans),
        },
        "length_and_readability": {
            "reading_a_section_words": _summarize(reading_a_words),
            "reading_b_section_words": _summarize(reading_b_words),
            "reading_c_section_words": _summarize(reading_c_words),
            "reading_c_flesch_kincaid_grade": _summarize(reading_c_fk),
            "reading_c_avg_sentence_words": _summarize(reading_c_sent_len),
            "reading_c_lexical_diversity_ttr": _summarize(reading_c_ttr),
            "reading_c_complex_word_ratio": _summarize(reading_c_complex_ratio),
            "translation_chinese_chars": _summarize(translation_zh_chars),
        },
    }


def collect_corpus_ngrams(normalized_dir: Path, n: int = 6) -> set:
    """Build a set of normalized n-grams from local past exams for originality checks."""
    ngrams = set()
    if not normalized_dir.exists():
        return ngrams
    for fpath in normalized_dir.glob("cet6-*.json"):
        try:
            rec = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception:
            continue
        for txt in (rec.get("sections_text") or {}).values():
            tokens = [t.lower() for t in tokenize_english(txt)]
            for i in range(0, max(0, len(tokens) - n + 1)):
                ngrams.add(" ".join(tokens[i : i + n]))
    return ngrams
