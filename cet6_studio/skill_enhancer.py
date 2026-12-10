"""Generate and iteratively enhance the CET-6 Exam Generator SKILL.md from corpus benchmarks and assessment reports."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cet6_studio.llm_client import chat_completion, is_llm_configured
from cet6_studio.metrics import DEFAULT_QUALITY_GATES, DIMENSION_WEIGHTS


RULE_LIBRARY: Dict[str, str] = {
    "fix_schema_compliance": (
        "- **Strict Schema Lock:** Output every required top-level field (`id`, `title`, `exam_type='CET-6'`, `sections`) "
        "and exact item counts: Writing (1), Listening (2 long conversations / 8 Qs, 2 passages / 7 Qs, 3 lectures / 10 Qs), "
        "Reading A (15 word-bank items A–O, 10 unique answers), Reading B (10–16 paragraphs, 10 statements), "
        "Reading C (2 passages × 5 MCQs), Translation (1 Chinese paragraph)."
    ),
    "calibrate_length_listening_long_conversations": (
        "- **Listening Long Conversations Length:** Keep each conversation script strictly within **240–360 words** "
        "(8–10 speaker turns) to match 140–160 wpm CET-6 audio pacing."
    ),
    "calibrate_length_listening_passages": (
        "- **Listening Passages Length:** Keep each listening passage strictly within **200–300 words**."
    ),
    "calibrate_length_listening_lectures": (
        "- **Listening Lectures Length:** Keep each lecture/report script within **320–480 words** "
        "(~1,100–1,350 words across all 3 lectures)."
    ),
    "calibrate_length_reading_a": (
        "- **Reading A Banked Cloze Length:** Keep the passage between **220–340 words** with 10 numbered blanks `___(26)___`..`___(35)___`."
    ),
    "calibrate_length_reading_b": (
        "- **Reading B Long Reading Length:** Total passage length across paragraphs A–K/O must be **950–1,450 words**."
    ),
    "calibrate_length_reading_c": (
        "- **Reading C Careful Reading Length:** Each of the 2 passages must be **360–520 words** across 3–5 cohesive paragraphs."
    ),
    "calibrate_length_translation": (
        "- **Translation Source Length:** Write **160–240 Chinese characters** on authentic CET-6 themes "
        "(Chinese culture, society, education, economy, or sustainability)."
    ),
    "calibrate_readability_grade": (
        "- **Readability Band Enforcement:** Target a Flesch-Kincaid Grade Level of **10.5–13.5** in Reading C and Listening Lectures "
        "using balanced complex clauses (17–24 words/sentence) rather than overly simple sentences."
    ),
    "increase_academic_vocabulary": (
        "- **Academic Vocabulary Density:** Ensure **15%–28%** of tokens in Reading C and Lectures are >=3-syllable academic/CET-6 words."
    ),
    "balance_answer_keys": (
        "- **Answer-Key Distribution Balance:** Across all 35 MCQs (Listening 1–25 + Reading C 46–55), distribute correct answers "
        "evenly across A/B/C/D (each letter between 20% and 30%, i.e., 7–10 occurrences)."
    ),
    "balance_option_lengths": (
        "- **Anti-Giveaway Option Symmetry:** Keep all 4 MCQ options parallel in grammar and length (within ±6 words); "
        "ensure the correct option is NOT systematically the longest answer (<25% of MCQs)."
    ),
    "require_complete_explanations": (
        "- **Evidence-Grounded Explanations:** Every question must include a concise explanation (>=30 chars) citing the exact "
        "passage paragraph or transcript cue and why key distractors are wrong."
    ),
    "include_writing_word_requirement": (
        "- **Explicit Writing Directions:** Always state the CET-6 requirement of **at least 150 words (and no more than 200 words)** in the writing prompt."
    ),
    "mark_banked_cloze_blanks": (
        "- **Visible Cloze Blank Markers:** Mark all 10 Reading A blanks explicitly as `___(26)___` through `___(35)___` inside the passage text."
    ),
    "enforce_reading_b_paraphrasing": (
        "- **Mandatory Reading B Paraphrasing:** Never copy 8+ consecutive verbatim words from the target paragraph into a matching statement; "
        "rephrase using synonyms and syntactic transformations."
    ),
    "enforce_chinese_translation_source": (
        "- **Authentic Chinese Translation Source:** Provide a cohesive Chinese paragraph (>=70% CJK characters) plus a natural English reference translation."
    ),
    "reduce_corpus_overlap": (
        "- **Zero-Plagiarism Originality:** Compose all passages, dialogues, and prompts from scratch; maintain <1% 6-gram overlap against real past CET-6 papers."
    ),
}


def _bump_minor(version: str) -> str:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)$", version.strip())
    if not m:
        return "1.1.0"
    major, minor, _ = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return f"{major}.{minor + 1}.0"


def _extract_version(skill_text: str) -> str:
    m = re.search(r"^version:\s*([0-9]+\.[0-9]+\.[0-9]+)", skill_text, re.MULTILINE)
    return m.group(1) if m else "1.0.0"


def generate_skill_from_baseline(
    baseline: Optional[Dict[str, Any]],
    skill_path: Path,
    version: str = "1.0.0",
) -> Path:
    """Generate a data-calibrated SKILL.md for CET-6 exam generation."""
    corpus = (baseline or {}).get("corpus") or {}
    lr = (baseline or {}).get("length_and_readability") or {}
    ans_dist = (baseline or {}).get("answer_key_distribution") or {}

    paper_count = corpus.get("paper_count", 0)
    year_range = corpus.get("year_range", [])
    year_str = f"{year_range[0]}–{year_range[1]}" if len(year_range) == 2 else "2015–2026"

    def _stat(key: str, field: str, default: Any) -> Any:
        entry = lr.get(key) or {}
        if entry.get("count", 0) > 0:
            return entry.get(field, default)
        return default

    fk_mean = _stat("reading_c_flesch_kincaid_grade", "mean", 11.8)
    fk_p10 = _stat("reading_c_flesch_kincaid_grade", "p10", 10.2)
    fk_p90 = _stat("reading_c_flesch_kincaid_grade", "p90", 13.4)
    sl_mean = _stat("reading_c_avg_sentence_words", "mean", 20.5)
    ttr_mean = _stat("reading_c_lexical_diversity_ttr", "mean", 0.48)
    cx_mean = _stat("reading_c_complex_word_ratio", "mean", 0.21)
    zh_p10 = _stat("translation_chinese_chars", "p10", 165)
    zh_p90 = _stat("translation_chinese_chars", "p90", 230)

    ls_dist = ans_dist.get("listening_mcq", {"A": 0.25, "B": 0.25, "C": 0.25, "D": 0.25})
    rc_dist = ans_dist.get("reading_c_mcq", {"A": 0.25, "B": 0.25, "C": 0.25, "D": 0.25})

    content = f"""---
name: cet6-exam-generator
version: {version}
description: Generate original, rubric-calibrated CET-6 (College English Test Band 6) mock exams in canonical JSON that pass all 5 automated quality gates.
---

# CET-6 Test Exam Generator Skill

Use this skill whenever generating a complete, original **CET-6 (大学英语六级)** mock exam in canonical JSON format (`exam_type: "CET-6"`).

## 1. Corpus Calibration Targets
Calibrated against **{paper_count} real CET-6 past papers ({year_str})** (aggregate statistics only):

| Metric | Real Corpus Reference | Generation Target |
|---|---:|---:|
| Total Score / Duration | 710 pts / 130 min | 710 pts / 130 min |
| Reading C Flesch-Kincaid Grade | mean {fk_mean} (p10–p90: {fk_p10}–{fk_p90}) | 10.0–13.8 |
| Reading C Avg Sentence Length | mean {sl_mean} words | 16–25 words |
| Reading C Lexical Diversity (TTR) | mean {ttr_mean} | 0.36–0.68 |
| Reading C Complex Word Ratio (>=3 syl) | mean {cx_mean} | 0.14–0.32 |
| Translation Chinese Length | p10–p90: {zh_p10}–{zh_p90} chars | 160–240 Chinese chars |
| Listening MCQ Answer Balance | A:{ls_dist.get('A')} B:{ls_dist.get('B')} C:{ls_dist.get('C')} D:{ls_dist.get('D')} | ~25% each (20%–30%) |
| Reading C MCQ Answer Balance | A:{rc_dist.get('A')} B:{rc_dist.get('B')} C:{rc_dist.get('C')} D:{rc_dist.get('D')} | ~25% each (20%–30%) |

## 2. Mandatory Exam Structure (Hard Gate: 100/100)
Produce a single JSON object with keys `id`, `title`, `exam_type` (`"CET-6"`), `metadata`, and `sections`:

1. **`writing`** (15%, 106.5 pts, 30 min): `directions`, `prompt` (explicitly stating >=150 and <=200 words), and `reference_essay` (150–220 words).
2. **`listening`** (35%, 248.5 pts, ~30 min, **25 MCQs total**):
   - `long_conversations`: **2 items**, **8 questions total** (4+4), **240–360 words** per script.
   - `passages`: **2 items**, **7 questions total** (3+4 or 4+3), **200–300 words** per script.
   - `lectures`: **3 items**, **10 questions total** (3+3+4), **320–480 words** per script.
3. **`reading_a_banked_cloze`** (5%, 35.5 pts):
   - `passage`: **220–340 words** with 10 explicit blank markers `___(26)___`..`___(35)___`.
   - `word_bank`: exact 15 keys `A`–`O` (mixed parts of speech: verbs, nouns, adjectives, adverbs).
   - `questions`: 10 items (26–35) with **unique** answers from `A`–`O` and explanations.
4. **`reading_b_matching`** (10%, 71.0 pts):
   - `paragraphs`: **10–16 labeled paragraphs** (`A`, `B`, ...), **950–1,450 words total**.
   - `questions`: 10 paraphrased statements (36–45) mapped to valid paragraph labels; **never copy 8+ verbatim words** from the target paragraph.
5. **`reading_c_careful`** (20%, 142.0 pts):
   - `passages`: **2 academic/analytical passages**, **360–520 words each**, **5 MCQs per passage** (46–55).
6. **`translation`** (15%, 106.5 pts, 30 min):
   - `source_chinese`: **160–240 Chinese characters** on Chinese culture, history, society, education, or economy.
   - `reference_english`: natural, idiomatic English translation.

## 3. Quality Metrics & Pass Gates
Every generated exam is scored by `cet6 assess` across 5 weighted dimensions:
- **Structural Compliance ({int(DIMENSION_WEIGHTS['structural_compliance']*100)}%):** Gate >= {DEFAULT_QUALITY_GATES['structural_compliance_min']}
- **Length & Pacing Fidelity ({int(DIMENSION_WEIGHTS['length_and_pacing']*100)}%):** Gate >= {DEFAULT_QUALITY_GATES['length_and_pacing_min']}
- **Lexical & Readability Calibration ({int(DIMENSION_WEIGHTS['lexical_and_readability']*100)}%):** Gate >= {DEFAULT_QUALITY_GATES['lexical_and_readability_min']}
- **Distractor & Answer Quality ({int(DIMENSION_WEIGHTS['distractor_and_answer_quality']*100)}%):** Gate >= {DEFAULT_QUALITY_GATES['distractor_and_answer_quality_min']}
- **Originality & Authenticity ({int(DIMENSION_WEIGHTS['originality_and_authenticity']*100)}%):** Gate >= {DEFAULT_QUALITY_GATES['originality_and_authenticity_min']}
- **Overall Pass Gate:** >= {DEFAULT_QUALITY_GATES['overall_min']}

## 4. Authoring Guardrails
- Keep all 4 MCQ options parallel in syntax and length so the correct answer is never an obvious longest-choice giveaway.
- Distribute MCQ answers evenly across A, B, C, and D across the 35 objective questions.
- Ground every explanation in a specific sentence/cue from the passage or script (>=30 chars).
- Write 100% original content; do not reuse sentences or prompts from past CET-6 papers.

## 5. Iterative Enhancement Rules
<!-- AUTO-ENHANCED RULES BELOW -->
"""
    skill_path.parent.mkdir(parents=True, exist_ok=True)
    skill_path.write_text(content, encoding="utf-8")
    return skill_path


def enhance_skill_from_assessments(
    reports: List[Dict[str, Any]],
    skill_path: Path,
    use_llm: bool = False,
) -> Dict[str, Any]:
    """Diagnose weak quality metrics across assessment reports and enhance SKILL.md."""
    if not skill_path.exists():
        generate_skill_from_baseline(None, skill_path)

    current_text = skill_path.read_text(encoding="utf-8")
    old_version = _extract_version(current_text)

    # Aggregate recommendations across all supplied reports
    seen_rule_ids: List[str] = []
    rec_messages: List[str] = []
    for rep in reports:
        for rec in rep.get("recommendations") or []:
            rid = rec.get("rule_id")
            if rid and rid not in seen_rule_ids:
                seen_rule_ids.append(rid)
                rec_messages.append(f"[{rec.get('dimension')}] {rec.get('message')}")

    added_rules: List[str] = []
    for rid in seen_rule_ids:
        rule_line = RULE_LIBRARY.get(rid)
        if rule_line and rule_line not in current_text:
            added_rules.append(rule_line)

    llm_note = None
    if use_llm and is_llm_configured() and rec_messages:
        prompt = (
            "You are improving a CET-6 exam generation SKILL.md based on automated quality assessment failures.\n"
            "Write 2-4 ultra-concise, concrete Markdown bullet rules (starting with '- **...:**') that fix these issues:\n"
            + "\n".join(rec_messages)
        )
        llm_note = chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        ).strip()
        for line in llm_note.splitlines():
            line = line.strip()
            if line.startswith("- ") and line not in current_text and line not in added_rules:
                added_rules.append(line)

    if not added_rules:
        return {
            "status": "unchanged",
            "version": old_version,
            "added_rules": [],
            "message": "All quality checks already covered by SKILL.md (or no failing metrics diagnosed).",
        }

    new_version = _bump_minor(old_version)
    updated_text = re.sub(
        r"^version:\s*[0-9]+\.[0-9]+\.[0-9]+",
        f"version: {new_version}",
        current_text,
        count=1,
        flags=re.MULTILINE,
    )
    marker = "<!-- AUTO-ENHANCED RULES BELOW -->"
    addition_block = (
        f"\n### v{new_version} ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})\n"
        + "\n".join(added_rules)
        + "\n"
    )
    if marker in updated_text:
        updated_text = updated_text.replace(marker, marker + addition_block, 1)
    else:
        updated_text = updated_text.rstrip() + "\n\n## 5. Iterative Enhancement Rules\n" + addition_block

    skill_path.write_text(updated_text, encoding="utf-8")

    # Record enhancement history in changelog.json beside SKILL.md
    changelog_path = skill_path.parent / "changelog.json"
    history: List[Dict[str, Any]] = []
    if changelog_path.exists():
        history = json.loads(changelog_path.read_text(encoding="utf-8"))
    avg_before = round(
        sum(float(r.get("overall_score", 0.0)) for r in reports) / max(1, len(reports)), 2
    )
    history.append(
        {
            "from_version": old_version,
            "to_version": new_version,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reports_analyzed": len(reports),
            "avg_score_before": avg_before,
            "diagnosed_rule_ids": seen_rule_ids,
            "added_rules": added_rules,
        }
    )
    changelog_path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "status": "enhanced",
        "from_version": old_version,
        "to_version": new_version,
        "added_rules": added_rules,
        "changelog_path": str(changelog_path),
    }
