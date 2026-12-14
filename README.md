# Exam4CET6WAI — CET-6 Exam Studio

Toolkit for **Exam4CET6WAI** to:
1. **Download & Normalize** real past CET-6 exams locally from public repositories (`luohui1/CETPath`, `Aron0525/English-past-papers`, `Gatsby666-jay/CET6-2025-2026`).
2. **Extract Real Corpus Benchmarks** (`benchmarks/cet6_baseline.json`) from 68 real CET-6 exams (2015–2026) — aggregate statistics only, with zero copyrighted text committed.
3. **Generate Original CET-6 Mock Exams** conforming to the official 710-point CET-6 schema, guided by a versioned Skill (`skills/cet6-exam-generator/SKILL.md`).
4. **Assess Test Exams with Clear Quality Metrics** across 5 weighted dimensions (0–100) and pass/fail quality gates.
5. **Generate & Enhance Generation Skills** via a closed-loop workflow (`assess -> diagnose weak metrics -> patch SKILL.md -> re-assess`).

---

## Quickstart

Requires **Python 3.9+** (zero external dependencies).

```bash
# 1. List available past-exam sources
python3 -m cet6_studio sources

# 2. Download real CET-6 past exams locally (saved to gitignored data/raw/)
python3 -m cet6_studio download --source cetpath

# 3. Normalize downloaded exams and extract statistical corpus benchmarks
python3 -m cet6_studio benchmark

# 4. Generate / recalibrate the CET-6 exam generation Skill from the baseline
python3 -m cet6_studio init-skill

# 5. Generate an original CET-6 mock exam
#    - Uses Kimi (KIMI_API_KEY) or DeepSeek (DEEPSEEK_API_KEY) automatically when set
#    - Falls back to deterministic offline generator otherwise
python3 -m cet6_studio generate --output examples/sample_generated_exam.json

# 6. Assess any generated exam against all 5 quality dimensions + corpus originality
python3 -m cet6_studio assess \
  --exam examples/sample_generated_exam.json \
  --output reports/sample_assessment_report.json

# 7. Diagnose weak metrics and enhance skills/cet6-exam-generator/SKILL.md
python3 -m cet6_studio enhance-skill --reports reports/sample_assessment_report.json
```

### LLM Configuration (Kimi Primary, DeepSeek Fallback)

To generate exams, run AI writing grading, or synthesize skill rules with an LLM, configure **Kimi (Moonshot AI)** (preferred) or **DeepSeek** (fallback):

```bash
# Option A: Kimi (Moonshot AI — primary)
export KIMI_API_KEY="your-kimi-key"                  # or MOONSHOT_API_KEY
export KIMI_BASE_URL="https://api.moonshot.cn/v1"    # optional
export KIMI_MODEL="kimi-k2-turbo-preview"            # optional

# Option B: DeepSeek (fallback if KIMI_API_KEY is not set)
export DEEPSEEK_API_KEY="your-deepseek-key"
export DEEPSEEK_BASE_URL="https://api.deepseek.com/v1"  # optional
export DEEPSEEK_MODEL="deepseek-chat"                   # optional

python3 -m cet6_studio generate --mode llm --topic "AI Governance and Green Energy"
```

---

## Quality Metrics Specification

Every CET-6 test exam is scored from **0–100** across **5 weighted dimensions**:

| Dimension | Weight | Pass Gate | What It Measures |
|---|---:|---:|---|
| **1. Structural Compliance** | 25% | `100.0` | Exact CET-6 schema: Writing (1), Listening (25 MCQs: 8+7+10), Reading A (15-word bank, 10 unique blanks), Reading B (10–16 paragraphs, 10 statements), Reading C (2×5 MCQs), Translation (1) |
| **2. Length & Pacing Fidelity** | 20% | `>= 80.0` | Per-section word/character counts calibrated to official CET-6 specs (Listening 200–480w, Banked Cloze 220–340w, Long Reading 950–1,450w, Careful Reading 360–520w/passage, Translation 160–240 Chinese chars) |
| **3. Lexical & Readability Calibration** | 20% | `>= 75.0` | Flesch-Kincaid Grade Level (10.0–13.8), avg sentence length (16–25w), lexical diversity TTR (0.36–0.68), and academic/complex >=3-syllable word ratio (14%–32%) vs. real CET-6 baseline |
| **4. Distractor & Answer Quality** | 20% | `>= 80.0` | A/B/C/D answer-key balance across 35 MCQs, option-length symmetry (penalizes longest-choice giveaways), zero duplicate options, and explanation coverage |
| **5. Originality & Authenticity** | 15% | `>= 85.0` | 6-gram originality overlap against local past-exam corpus, explicit 150-word writing prompt, 10 cloze blank markers, Reading B paraphrasing (no 8+ word verbatim copies), authentic Chinese translation source |
| **Overall** | **100%** | **`>= 85.0`** | Weighted sum; exam passes only when **all** dimension gates and overall gate pass |

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
PYTHONPATH=. .venv/bin/pytest backend/tests/test_api.py -v
```

---

## Iteration 1 Responsive Web App (Next.js + FastAPI)

Implements the score-ROI PDCA MVP (`DEV-10` / `DEV-11`): structured Main Panel (PDCA & Daily/Target-Date Plan, Score History/Comparison/Drill-Down, Listening Studio, Reading Trainer, Writing & Translation Rubric Studio, Mistake Book & Context-Linked SRS) paired with a docked **Function-Area Context-Aware AI Chat** supporting voice Q&A, inline audio clip looping, and typed interactive widgets.

```bash
# 1. Start FastAPI backend (port 8000)
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
PYTHONPATH=. .venv/bin/uvicorn backend.app.main:app --reload --port 8000

# 2. Start Next.js frontend (port 3000, proxies /api/* to :8000)
cd frontend && npm install && npm run dev
```

### Deployment (Docker Compose or Vercel + Render/Railway)

Each browser tester automatically receives an isolated workspace via a persistent `X-Session-Id` header, and Linux containers use `edge-tts` neural voices (`audio/mpeg`) with `espeak-ng` as offline fallback.

**Option 1 — Single Cloud VM (Docker Compose, recommended for China/HK/SG servers):**
```bash
cp .env.example .env
# Edit .env and set KIMI_API_KEY (or DEEPSEEK_API_KEY later)
docker compose up -d --build
# Open http://<your-server-ip>:3000 (put Caddy or Nginx in front for HTTPS)
```

**Option 2 — Vercel (frontend) + Render / Railway (backend):**
1. Deploy `backend/Dockerfile` on Render or Railway with env `KIMI_API_KEY` (and persistent disk mounted at `/app/data`).
2. Deploy `frontend/` on Vercel with env `BACKEND_URL=https://<your-backend-url>` (or `NEXT_PUBLIC_API_BASE=https://<your-backend-url>`).

---

## Copyright & Data Boundary

Real CET-6 past papers and listening audio are copyrighted by NEEA / their original publishers. Raw downloaded files live under `data/raw/` and `data/normalized/`, which are `.gitignore`d and never committed to this repository. Only aggregate statistical metrics (`benchmarks/cet6_baseline.json`) and original generated mock exams are tracked in Git.
