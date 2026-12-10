---
name: cet6-exam-generator
version: 1.1.0
description: Generate original, rubric-calibrated CET-6 (College English Test Band 6) mock exams in canonical JSON that pass all 5 automated quality gates.
---

# CET-6 Test Exam Generator Skill

Use this skill whenever generating a complete, original **CET-6 (大学英语六级)** mock exam in canonical JSON format (`exam_type: "CET-6"`).

## 1. Corpus Calibration Targets
Calibrated against **68 real CET-6 past papers (2015–2026)** (aggregate statistics only):

| Metric | Real Corpus Reference | Generation Target |
|---|---:|---:|
| Total Score / Duration | 710 pts / 130 min | 710 pts / 130 min |
| Reading C Flesch-Kincaid Grade | mean 11.8 (p10–p90: 10.2–13.4) | 10.0–13.8 |
| Reading C Avg Sentence Length | mean 20.5 words | 16–25 words |
| Reading C Lexical Diversity (TTR) | mean 0.4 | 0.36–0.68 |
| Reading C Complex Word Ratio (>=3 syl) | mean 0.16 | 0.14–0.32 |
| Translation Chinese Length | p10–p90: 165–230 chars | 160–240 Chinese chars |
| Listening MCQ Answer Balance | A:0.2565 B:0.2441 C:0.2412 D:0.2582 | ~25% each (20%–30%) |
| Reading C MCQ Answer Balance | A:0.2603 B:0.2456 C:0.25 D:0.2441 | ~25% each (20%–30%) |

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
- **Structural Compliance (25%):** Gate >= 100.0
- **Length & Pacing Fidelity (20%):** Gate >= 80.0
- **Lexical & Readability Calibration (20%):** Gate >= 75.0
- **Distractor & Answer Quality (20%):** Gate >= 80.0
- **Originality & Authenticity (15%):** Gate >= 85.0
- **Overall Pass Gate:** >= 85.0

## 4. Authoring Guardrails
- Keep all 4 MCQ options parallel in syntax and length so the correct answer is never an obvious longest-choice giveaway.
- Distribute MCQ answers evenly across A, B, C, and D across the 35 objective questions.
- Ground every explanation in a specific sentence/cue from the passage or script (>=30 chars).
- Write 100% original content; do not reuse sentences or prompts from past CET-6 papers.

## 5. Iterative Enhancement Rules
<!-- AUTO-ENHANCED RULES BELOW -->
### v1.1.0 (2026-12-10)
- **Listening Passages Length:** Keep each listening passage strictly within **200–300 words**.
- **Reading B Long Reading Length:** Total passage length across paragraphs A–K/O must be **950–1,450 words**.
- **Reading C Careful Reading Length:** Each of the 2 passages must be **360–520 words** across 3–5 cohesive paragraphs.
- **Readability Band Enforcement:** Target a Flesch-Kincaid Grade Level of **10.5–13.5** in Reading C and Listening Lectures using balanced complex clauses (17–24 words/sentence) rather than overly simple sentences.

