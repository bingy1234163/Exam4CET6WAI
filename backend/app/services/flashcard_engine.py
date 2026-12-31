"""
WordRememberWAI Phase 1 FSRS Flashcard Engine integrated into Exam4CET6WAI.
Provides FSRS scheduling, interval previews, leech detection, exam-date pacing,
curated CET-6 Core wordbook seeding, and CSV import.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import io
import json
import math
import sqlite3
from typing import Any, Dict, List, Literal, Optional
import uuid

Rating = Literal["again", "hard", "good", "easy"]
CardState = Literal["new", "learning", "review", "relearning"]

RATING_MAP: Dict[Rating, int] = {"again": 1, "hard": 2, "good": 3, "easy": 4}
LEECH_LAPSE_THRESHOLD = 4

DECK_META: Dict[str, Dict[str, str]] = {
    "context": {
        "name": "Exam Context Deck",
        "description": "Words saved from Reading, Listening, Writing, and AI Coach.",
    },
    "cet6_core": {
        "name": "CET-6 High-Frequency Core",
        "description": "Curated academic & exam-frequency CET-6 words with roots, collocations & sentences.",
    },
    "custom": {
        "name": "My Custom Deck",
        "description": "Manually added or CSV-imported vocabulary flashcards.",
    },
}

CET6_CORE_WORDBOOK: List[Dict[str, str]] = [
    {
        "word": "resilient",
        "phonetic": "/rɪˈzɪliənt/",
        "pos": "adj.",
        "meaning": "有弹性的；能迅速恢复的；有韧性的",
        "meaning_en": "able to recover quickly from difficult conditions",
        "source_sentence": "Urban transit systems must become more resilient to extreme weather events.",
        "collocations": "resilient economy; emotionally resilient; resilient infrastructure",
        "roots_affixes": "re- (back) + sil (leap) + -ent → leaping back",
        "confusable_words": "reluctant (不情愿的) vs. resilient (有韧性的)",
        "mnemonic": "Think of a spring leaping back (re-sil) after pressure.",
    },
    {
        "word": "ubiquitous",
        "phonetic": "/juːˈbɪkwɪtəs/",
        "pos": "adj.",
        "meaning": "无处不在的；普遍存在的",
        "meaning_en": "present, appearing, or found everywhere",
        "source_sentence": "Mobile payment QR codes have become ubiquitous across Chinese university campuses.",
        "collocations": "ubiquitous computing; ubiquitous presence; become ubiquitous",
        "roots_affixes": "ubique (everywhere) + -ous (adj.)",
        "confusable_words": "ambiguous (模棱两可的) vs. ubiquitous (无处不在的)",
        "mnemonic": "Ubi- (everywhere) + quit-ous → you can't quit seeing it everywhere.",
    },
    {
        "word": "mitigate",
        "phonetic": "/ˈmɪtɪɡeɪt/",
        "pos": "v.",
        "meaning": "减轻；缓和；缓解",
        "meaning_en": "to make something less severe, harmful, or painful",
        "source_sentence": "Planting urban tree canopies helps mitigate summer heat-island effects.",
        "collocations": "mitigate risks; mitigate climate change; mitigate the impact",
        "roots_affixes": "mitis (soft/mild) + -igate (make)",
        "confusable_words": "migrate (迁徙) vs. mitigate (缓解)",
        "mnemonic": "Miti- sounds like 'mild' → make a problem milder.",
    },
    {
        "word": "exacerbate",
        "phonetic": "/ɪɡˈzæsərbeɪt/",
        "pos": "v.",
        "meaning": "使恶化；加剧",
        "meaning_en": "to make a problem, bad situation, or negative feeling worse",
        "source_sentence": "Sleep deprivation can exacerbate test anxiety before major university exams.",
        "collocations": "exacerbate tensions; exacerbate inequality; exacerbate a crisis",
        "roots_affixes": "ex- (out/fully) + acerb (bitter/harsh) + -ate",
        "confusable_words": "exaggerate (夸大) vs. exacerbate (加剧恶化)",
        "mnemonic": "Ex-acerb-ate → make an already bitter situation even harsher.",
    },
    {
        "word": "pragmatic",
        "phonetic": "/præɡˈmætɪk/",
        "pos": "adj.",
        "meaning": "务实的；实用主义的",
        "meaning_en": "dealing with things sensibly and realistically rather than theoretically",
        "source_sentence": "Policy makers adopted a pragmatic approach to balancing green energy and industrial growth.",
        "collocations": "pragmatic approach; pragmatic solution; pragmatic decision",
        "roots_affixes": "pragma (deed/action) + -tic",
        "confusable_words": "dogmatic (教条的) vs. pragmatic (务实的)",
        "mnemonic": "Pragmatic focuses on practical action, opposite of dogmatic theory.",
    },
    {
        "word": "unprecedented",
        "phonetic": "/ʌnˈpresɪdentɪd/",
        "pos": "adj.",
        "meaning": "史无前例的；空前的",
        "meaning_en": "never done or known before",
        "source_sentence": "Generative AI has introduced unprecedented shifts in how students research and write.",
        "collocations": "unprecedented scale; unprecedented growth; at an unprecedented rate",
        "roots_affixes": "un- (not) + pre- (before) + ced (go) + -ent + -ed",
        "confusable_words": "unpredictable (不可预测的) vs. unprecedented (前所未有的)",
        "mnemonic": "No precedent went before it → never seen before.",
    },
    {
        "word": "scrutinize",
        "phonetic": "/ˈskruːtənaɪz/",
        "pos": "v.",
        "meaning": "仔细审查；细查",
        "meaning_en": "to examine or inspect closely and thoroughly",
        "source_sentence": "Reviewers carefully scrutinize experimental methodology before approving publication.",
        "collocations": "scrutinize data; closely scrutinize; under public scrutiny",
        "roots_affixes": "scrut (examine closely) + -ize",
        "confusable_words": "criticize (批评) vs. scrutinize (仔细审查)",
        "mnemonic": "Scrutinize = inspect every screw and detail.",
    },
    {
        "word": "complement",
        "phonetic": "/ˈkɒmplɪment/",
        "pos": "v./n.",
        "meaning": "补充；使完善；互补物",
        "meaning_en": "to add to something in a way that enhances or improves it",
        "source_sentence": "Interactive flashcards complement mock exams by reinforcing weak vocabulary.",
        "collocations": "complement each other; a perfect complement to",
        "roots_affixes": "com- (together) + ple (fill) + -ment → fill to complete",
        "confusable_words": "compliment (赞美, i) vs. complement (互补, e = complete)",
        "mnemonic": "ComplEment has an E like complEte; complIment has an I like 'I praise you'.",
    },
    {
        "word": "disparity",
        "phonetic": "/dɪˈspærəti/",
        "pos": "n.",
        "meaning": "差距；悬殊；不平等",
        "meaning_en": "a great difference, especially one linked to unfairness",
        "source_sentence": "Researchers highlighted a growing disparity in digital access between rural and urban schools.",
        "collocations": "income disparity; regional disparity; bridge the disparity",
        "roots_affixes": "dis- (apart) + par (equal) + -ity → not equal",
        "confusable_words": "despair (绝望) vs. disparity (差距)",
        "mnemonic": "Dis-par-ity = lack of parity (equality).",
    },
    {
        "word": "catalyst",
        "phonetic": "/ˈkætəlɪst/",
        "pos": "n.",
        "meaning": "催化剂；促使变化的因素",
        "meaning_en": "a person or thing that precipitates an event or rapid change",
        "source_sentence": "High-speed rail served as a powerful catalyst for regional economic integration.",
        "collocations": "act as a catalyst; catalyst for change; social catalyst",
        "roots_affixes": "cata- (down) + lys (loosen)",
        "confusable_words": "catastrophe (灾难) vs. catalyst (催化剂)",
        "mnemonic": "In chemistry and society, a catalyst speeds up change without being used up.",
    },
    {
        "word": "deteriorate",
        "phonetic": "/dɪˈtɪəriəreɪt/",
        "pos": "v.",
        "meaning": "恶化；退化；变坏",
        "meaning_en": "to become progressively worse",
        "source_sentence": "Without regular maintenance, coastal wetlands can deteriorate within a single decade.",
        "collocations": "deteriorate rapidly; deteriorating air quality; mental health deteriorates",
        "roots_affixes": "deterior (worse) + -ate",
        "confusable_words": "decorate (装饰) vs. deteriorate (恶化)",
        "mnemonic": "Deter-ior-ate → tear down gradually into a worse state.",
    },
    {
        "word": "ambivalent",
        "phonetic": "/æmˈbɪvələnt/",
        "pos": "adj.",
        "meaning": "矛盾心理的；举棋不定的",
        "meaning_en": "having mixed feelings or contradictory ideas about someone or something",
        "source_sentence": "Many commuters remain ambivalent about driverless taxis despite safety improvements.",
        "collocations": "feel ambivalent about; ambivalent attitude",
        "roots_affixes": "ambi- (both) + val (strength/worth) + -ent",
        "confusable_words": "ambiguous (语义模糊) vs. ambivalent (内心矛盾)",
        "mnemonic": "Ambi- (both sides) + val (pull) → pulled in both directions.",
    },
    {
        "word": "substantiate",
        "phonetic": "/səbˈstænʃieɪt/",
        "pos": "v.",
        "meaning": "证实；用证据支持",
        "meaning_en": "to provide evidence to prove the truth of a claim",
        "source_sentence": "The author cited three longitudinal studies to substantiate her central argument.",
        "collocations": "substantiate a claim; unsubstantiated rumor; substantiate with data",
        "roots_affixes": "sub- + stant (stand) + -iate → give substance to stand on",
        "confusable_words": "substitute (替代) vs. substantiate (证实)",
        "mnemonic": "Give solid substance (evidence) to a claim.",
    },
    {
        "word": "proliferate",
        "phonetic": "/prəˈlɪfəreɪt/",
        "pos": "v.",
        "meaning": "激增；迅速扩散",
        "meaning_en": "to increase rapidly in numbers; multiply",
        "source_sentence": "Short-video study channels have proliferated on social platforms over the past five years.",
        "collocations": "proliferate rapidly; nuclear proliferation; proliferation of apps",
        "roots_affixes": "proli (offspring) + fer (bear/produce) + -ate",
        "confusable_words": "prosper (繁荣) vs. proliferate (激增扩散)",
        "mnemonic": "Pro-life-rate → life multiplying at a rapid rate.",
    },
    {
        "word": "alleviate",
        "phonetic": "/əˈliːvieɪt/",
        "pos": "v.",
        "meaning": "减轻；缓解（痛苦/压力）",
        "meaning_en": "to make suffering, deficiency, or a problem less severe",
        "source_sentence": "Flexible commuting schedules can significantly alleviate rush-hour congestion.",
        "collocations": "alleviate poverty; alleviate stress; alleviate symptoms",
        "roots_affixes": "al- (to) + levi (light) + -ate → make lighter",
        "confusable_words": "elevate (提升) vs. alleviate (减轻)",
        "mnemonic": "Al-levi-ate → levitate the weight off your shoulders.",
    },
    {
        "word": "inadvertently",
        "phonetic": "/ˌɪnədˈvɜːrtəntli/",
        "pos": "adv.",
        "meaning": "无意地；不经意地",
        "meaning_en": "without intention; accidentally",
        "source_sentence": "Automated hiring models may inadvertently penalize applicants from non-traditional majors.",
        "collocations": "inadvertently reveal; inadvertently cause; inadvertent error",
        "roots_affixes": "in- (not) + ad- (to) + vert (turn) + -ent + -ly",
        "confusable_words": "inevitably (不可避免地) vs. inadvertently (无意地)",
        "mnemonic": "Didn't turn (vert) attention to it → done unintentionally.",
    },
    {
        "word": "viable",
        "phonetic": "/ˈvaɪəbl/",
        "pos": "adj.",
        "meaning": "可行的；切实可行的",
        "meaning_en": "capable of working successfully; feasible",
        "source_sentence": "Battery recycling is rapidly becoming an economically viable alternative to mining.",
        "collocations": "viable alternative; commercially viable; viable solution",
        "roots_affixes": "vi (life/way) + -able → able to live/work",
        "confusable_words": "visible (可见的) vs. viable (可行的)",
        "mnemonic": "Via (a way) + able → there is a workable way forward.",
    },
    {
        "word": "undermine",
        "phonetic": "/ˌʌndərˈmaɪn/",
        "pos": "v.",
        "meaning": "逐渐削弱；破坏",
        "meaning_en": "to erode the base or foundation; lessen effectiveness gradually",
        "source_sentence": "Poor classroom acoustics can quietly undermine listening comprehension.",
        "collocations": "undermine confidence; undermine trust; undermine credibility",
        "roots_affixes": "under + mine (dig beneath)",
        "confusable_words": "underline (强调/画下划线) vs. undermine (削弱破坏)",
        "mnemonic": "Digging a mine underneath weakens the foundation.",
    },
]


@dataclass
class FsrsState:
    state: CardState
    stability: float
    difficulty: float
    reps: int
    lapses: int
    last_review_at: Optional[datetime]
    due_at: datetime


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(val: str) -> Optional[datetime]:
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def retrievability(elapsed_days: float, stability: float) -> float:
    if stability <= 0:
        return 0.0
    t = max(0.0, elapsed_days)
    return (1.0 + t / (9.0 * stability)) ** -1.0


def next_interval_days(stability: float, target_retention: float = 0.9) -> float:
    r = min(max(target_retention, 0.7), 0.97)
    raw = 9.0 * stability * (1.0 / r - 1.0)
    return max(1.0, round(raw, 2))


def compute_fsrs_review(
    cur: FsrsState,
    rating: Rating,
    now: Optional[datetime] = None,
    target_retention: float = 0.9,
) -> FsrsState:
    ts = now or _now_utc()
    g = RATING_MAP[rating]

    elapsed = 0.0
    if cur.last_review_at is not None:
        elapsed = max(0.0, (ts - cur.last_review_at).total_seconds() / 86400.0)

    if cur.state == "new" or cur.stability <= 0:
        init_s = {1: 0.4, 2: 1.0, 3: 3.0, 4: 7.0}[g]
        init_d = {1: 7.2, 2: 6.0, 3: 5.0, 4: 3.5}[g]
        if g == 1:
            due = ts + timedelta(minutes=10)
            next_state: CardState = "learning"
            lapses = cur.lapses + 1
        elif g == 2:
            due = ts + timedelta(hours=12)
            next_state = "learning"
            lapses = cur.lapses
        else:
            days = next_interval_days(init_s, target_retention)
            due = ts + timedelta(days=days)
            next_state = "review"
            lapses = cur.lapses
        return FsrsState(
            state=next_state,
            stability=round(init_s, 3),
            difficulty=round(init_d, 3),
            reps=cur.reps + 1,
            lapses=lapses,
            last_review_at=ts,
            due_at=due,
        )

    r = retrievability(elapsed, cur.stability)
    delta_d = {1: 1.1, 2: 0.4, 3: -0.15, 4: -0.6}[g]
    new_d = min(10.0, max(1.0, cur.difficulty + delta_d))
    new_d = 0.9 * new_d + 0.1 * 5.0

    if g == 1:
        new_s = max(0.5, cur.stability * 0.25)
        due = ts + timedelta(minutes=15)
        return FsrsState(
            state="relearning",
            stability=round(new_s, 3),
            difficulty=round(new_d, 3),
            reps=cur.reps + 1,
            lapses=cur.lapses + 1,
            last_review_at=ts,
            due_at=due,
        )

    hard_penalty = 0.8 if g == 2 else 1.0
    easy_bonus = 1.35 if g == 4 else 1.0
    difficulty_factor = max(0.4, (11.0 - new_d) / 6.0)
    recall_gain = 1.0 + difficulty_factor * (1.0 + (1.0 - r) * 2.5) * hard_penalty * easy_bonus
    new_s = max(cur.stability + 0.5, cur.stability * recall_gain)
    days = next_interval_days(new_s, target_retention)
    return FsrsState(
        state="review",
        stability=round(new_s, 3),
        difficulty=round(new_d, 3),
        reps=cur.reps + 1,
        lapses=cur.lapses,
        last_review_at=ts,
        due_at=ts + timedelta(days=days),
    )


def preview_intervals(cur: FsrsState, now: Optional[datetime] = None) -> Dict[str, str]:
    ts = now or _now_utc()
    out: Dict[str, str] = {}
    for rating in ("again", "hard", "good", "easy"):
        nxt = compute_fsrs_review(cur, rating, now=ts)
        delta_sec = max(60, int((nxt.due_at - ts).total_seconds()))
        if delta_sec < 3600:
            out[rating] = f"{max(1, delta_sec // 60)}m"
        elif delta_sec < 86400:
            out[rating] = f"{max(1, round(delta_sec / 3600))}h"
        else:
            out[rating] = f"{max(1, round(delta_sec / 86400))}d"
    return out


def _row_to_fsrs(r: sqlite3.Row) -> FsrsState:
    keys = set(r.keys())
    state_raw = (r["state"] if "state" in keys else "") or ("new" if int(r["reviews_count"] or 0) == 0 else "review")
    if state_raw not in ("new", "learning", "review", "relearning"):
        state_raw = "new"
    stability = float(r["stability"]) if "stability" in keys and r["stability"] is not None else 0.0
    if stability <= 0 and state_raw != "new":
        stability = max(1.0, float(r["interval_days"] or 1.0))
    difficulty = float(r["difficulty"]) if "difficulty" in keys and r["difficulty"] is not None else 5.0
    lapses = int(r["lapses"]) if "lapses" in keys and r["lapses"] is not None else 0
    last_rev = _parse_iso(r["last_review_at"]) if "last_review_at" in keys else None
    due_at = _parse_iso(r["next_review_at"]) or _now_utc()
    return FsrsState(
        state=state_raw,  # type: ignore[arg-type]
        stability=stability,
        difficulty=difficulty,
        reps=int(r["reviews_count"] or 0),
        lapses=lapses,
        last_review_at=last_rev,
        due_at=due_at,
    )


def serialize_card(r: sqlite3.Row, now: Optional[datetime] = None) -> Dict[str, Any]:
    ts = now or _now_utc()
    keys = set(r.keys())
    fsrs = _row_to_fsrs(r)
    elapsed_days = (
        max(0.0, (ts - fsrs.last_review_at).total_seconds() / 86400.0)
        if fsrs.last_review_at is not None
        else 0.0
    )
    ret_pct = round(retrievability(elapsed_days, fsrs.stability) * 100, 1) if fsrs.stability > 0 else 0.0
    is_due = fsrs.state == "new" or fsrs.due_at <= ts
    return {
        "id": r["id"],
        "word": r["word"],
        "meaning": r["meaning"],
        "meaning_en": r["meaning_en"] if "meaning_en" in keys else "",
        "phonetic": r["phonetic"] if "phonetic" in keys else "",
        "pos": r["pos"] if "pos" in keys else "",
        "source_sentence": r["source_sentence"],
        "collocations": r["collocations"] if "collocations" in keys else "",
        "roots_affixes": r["roots_affixes"] if "roots_affixes" in keys else "",
        "confusable_words": r["confusable_words"] if "confusable_words" in keys else "",
        "mnemonic": r["mnemonic"] if "mnemonic" in keys else "",
        "deck_id": (r["deck_id"] if "deck_id" in keys else "") or "context",
        "section": r["section"],
        "question_number": r["question_number"],
        "audio_ref": json.loads(r["audio_ref_json"] or "{}"),
        "interval_days": round(float(r["interval_days"] or 1.0), 2),
        "ease_factor": round(float(r["ease_factor"] or 2.5), 2),
        "next_review_at": r["next_review_at"],
        "reviews_count": fsrs.reps,
        "state": fsrs.state,
        "stability": round(fsrs.stability, 2),
        "difficulty": round(fsrs.difficulty, 2),
        "lapses": fsrs.lapses,
        "is_leech": fsrs.lapses >= LEECH_LAPSE_THRESHOLD,
        "is_due": is_due,
        "is_mastered": fsrs.state == "review" and fsrs.stability >= 14.0,
        "retrievability_pct": ret_pct,
        "interval_previews": preview_intervals(fsrs, now=ts),
    }


def list_flashcards(
    conn: sqlite3.Connection,
    user_id: str,
    deck_id: str = "all",
    filter_mode: str = "all",
) -> List[Dict[str, Any]]:
    now = _now_utc()
    if deck_id and deck_id != "all":
        rows = conn.execute(
            "SELECT * FROM vocab_cards WHERE user_id = ? AND deck_id = ? ORDER BY next_review_at ASC",
            (user_id, deck_id),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM vocab_cards WHERE user_id = ? ORDER BY next_review_at ASC",
            (user_id,),
        ).fetchall()
    cards = [serialize_card(r, now=now) for r in rows]
    seen_words: set[str] = set()
    deduped: List[Dict[str, Any]] = []
    for c in cards:
        key = str(c.get("word", "")).strip().lower()
        if key and key in seen_words:
            continue
        if key:
            seen_words.add(key)
        deduped.append(c)
    cards = deduped
    if filter_mode == "due":
        cards = [c for c in cards if c["is_due"]]
    elif filter_mode == "new":
        cards = [c for c in cards if c["state"] == "new"]
    elif filter_mode == "leeches":
        cards = [c for c in cards if c["is_leech"]]
    elif filter_mode == "mastered":
        cards = [c for c in cards if c["is_mastered"]]
    return cards


def list_decks(conn: sqlite3.Connection, user_id: str) -> List[Dict[str, Any]]:
    cards = list_flashcards(conn, user_id, deck_id="all", filter_mode="all")
    by_deck: Dict[str, List[Dict[str, Any]]] = {"context": [], "cet6_core": [], "custom": []}
    for c in cards:
        d = c["deck_id"] or "context"
        by_deck.setdefault(d, []).append(c)

    decks: List[Dict[str, Any]] = []
    for d_id, items in by_deck.items():
        meta = DECK_META.get(d_id, {"name": d_id.replace("_", " ").title(), "description": "Custom vocabulary deck."})
        decks.append(
            {
                "id": d_id,
                "name": meta["name"],
                "description": meta["description"],
                "total": len(items),
                "due": sum(1 for x in items if x["is_due"]),
                "new": sum(1 for x in items if x["state"] == "new"),
                "leeches": sum(1 for x in items if x["is_leech"]),
                "mastered": sum(1 for x in items if x["is_mastered"]),
            }
        )
    return decks


def create_flashcard(
    conn: sqlite3.Connection,
    user_id: str,
    word: str,
    meaning: str = "",
    source_sentence: str = "",
    section: str = "general",
    question_number: Optional[int] = None,
    audio_ref: Optional[Dict[str, Any]] = None,
    deck_id: str = "context",
    phonetic: str = "",
    pos: str = "",
    meaning_en: str = "",
    collocations: str = "",
    roots_affixes: str = "",
    confusable_words: str = "",
    mnemonic: str = "",
) -> Dict[str, Any]:
    clean_word = word.strip()
    existing = conn.execute(
        "SELECT * FROM vocab_cards WHERE user_id = ? AND LOWER(TRIM(word)) = LOWER(?)",
        (user_id, clean_word),
    ).fetchone()
    if existing:
        # Enrich missing metadata on existing card instead of creating a duplicate
        updates: Dict[str, Any] = {}
        if meaning.strip() and (not existing["meaning"] or existing["meaning"] == "Saved from CET-6 context"):
            updates["meaning"] = meaning.strip()
        if meaning_en.strip() and not existing["meaning_en"]:
            updates["meaning_en"] = meaning_en.strip()
        if phonetic.strip() and not existing["phonetic"]:
            updates["phonetic"] = phonetic.strip()
        if pos.strip() and not existing["pos"]:
            updates["pos"] = pos.strip()
        if source_sentence.strip() and not existing["source_sentence"]:
            updates["source_sentence"] = source_sentence.strip()
        if collocations.strip() and not existing["collocations"]:
            updates["collocations"] = collocations.strip()
        if roots_affixes.strip() and not existing["roots_affixes"]:
            updates["roots_affixes"] = roots_affixes.strip()
        if confusable_words.strip() and not existing["confusable_words"]:
            updates["confusable_words"] = confusable_words.strip()
        if mnemonic.strip() and not existing["mnemonic"]:
            updates["mnemonic"] = mnemonic.strip()
        if updates:
            set_sql = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE vocab_cards SET {set_sql} WHERE id = ?",
                (*updates.values(), existing["id"]),
            )
            conn.commit()
            existing = conn.execute("SELECT * FROM vocab_cards WHERE id = ?", (existing["id"],)).fetchone()
        return serialize_card(existing)

    card_id = f"vc-{uuid.uuid4().hex[:8]}"
    now_iso = _now_utc().isoformat()
    conn.execute(
        """
        INSERT INTO vocab_cards (
            id, user_id, word, meaning, source_sentence, section,
            question_number, audio_ref_json, interval_days, ease_factor,
            next_review_at, reviews_count, created_at,
            deck_id, phonetic, pos, meaning_en, collocations,
            roots_affixes, confusable_words, mnemonic,
            state, stability, difficulty, lapses, last_review_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1.0, 2.5, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', 0.0, 5.0, 0, '')
        """,
        (
            card_id,
            user_id,
            clean_word,
            meaning.strip() or "Saved from CET-6 context",
            source_sentence.strip(),
            section or "general",
            question_number,
            json.dumps(audio_ref or {}),
            now_iso,
            now_iso,
            deck_id or "context",
            phonetic.strip(),
            pos.strip(),
            meaning_en.strip(),
            collocations.strip(),
            roots_affixes.strip(),
            confusable_words.strip(),
            mnemonic.strip(),
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM vocab_cards WHERE id = ?", (card_id,)).fetchone()
    return serialize_card(row)


def seed_cet6_wordbook(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    existing_words = {
        str(r["word"]).strip().lower()
        for r in conn.execute(
            "SELECT word FROM vocab_cards WHERE user_id = ?",
            (user_id,),
        ).fetchall()
    }
    added = 0
    for item in CET6_CORE_WORDBOOK:
        if item["word"].lower() in existing_words:
            continue
        create_flashcard(
            conn,
            user_id=user_id,
            word=item["word"],
            meaning=item["meaning"],
            meaning_en=item["meaning_en"],
            phonetic=item["phonetic"],
            pos=item["pos"],
            source_sentence=item["source_sentence"],
            collocations=item["collocations"],
            roots_affixes=item["roots_affixes"],
            confusable_words=item["confusable_words"],
            mnemonic=item["mnemonic"],
            section="cet6_core",
            deck_id="cet6_core",
        )
        added += 1
    return {"added": added, "total_in_deck": len(CET6_CORE_WORDBOOK)}


def import_csv_cards(
    conn: sqlite3.Connection,
    user_id: str,
    csv_text: str,
    deck_id: str = "custom",
) -> Dict[str, Any]:
    reader = csv.reader(io.StringIO(csv_text.strip()))
    added = 0
    for idx, row in enumerate(reader):
        if not row or not row[0].strip():
            continue
        word = row[0].strip()
        if idx == 0 and word.lower() in ("word", "term", "vocabulary"):
            continue
        meaning = row[1].strip() if len(row) > 1 else ""
        sentence = row[2].strip() if len(row) > 2 else ""
        phonetic = row[3].strip() if len(row) > 3 else ""
        pos = row[4].strip() if len(row) > 4 else ""
        create_flashcard(
            conn,
            user_id=user_id,
            word=word,
            meaning=meaning,
            source_sentence=sentence,
            phonetic=phonetic,
            pos=pos,
            section="custom",
            deck_id=deck_id or "custom",
        )
        added += 1
    return {"imported": added, "deck_id": deck_id or "custom"}


def review_flashcard(
    conn: sqlite3.Connection,
    user_id: str,
    card_id: str,
    rating: Rating,
) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM vocab_cards WHERE id = ? AND user_id = ?",
        (card_id, user_id),
    ).fetchone()
    if not row:
        return None

    now = _now_utc()
    cur = _row_to_fsrs(row)
    nxt = compute_fsrs_review(cur, rating, now=now)
    interval_days = max(0.01, round((nxt.due_at - now).total_seconds() / 86400.0, 2))
    # Maintain ease_factor compatibility for legacy callers
    ease = round(max(1.3, min(3.0, 3.2 - nxt.difficulty * 0.15)), 2)

    conn.execute(
        """
        UPDATE vocab_cards
        SET interval_days = ?, ease_factor = ?, next_review_at = ?, reviews_count = ?,
            state = ?, stability = ?, difficulty = ?, lapses = ?, last_review_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            interval_days,
            ease,
            nxt.due_at.isoformat(),
            nxt.reps,
            nxt.state,
            nxt.stability,
            nxt.difficulty,
            nxt.lapses,
            now.isoformat(),
            card_id,
            user_id,
        ),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM vocab_cards WHERE id = ?", (card_id,)).fetchone()
    return serialize_card(updated, now=now)


def get_flashcard_stats(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    now = _now_utc()
    cards = list_flashcards(conn, user_id, deck_id="all", filter_mode="all")
    total = len(cards)
    due = sum(1 for c in cards if c["is_due"])
    new_cnt = sum(1 for c in cards if c["state"] == "new")
    leeches = sum(1 for c in cards if c["is_leech"])
    mastered = sum(1 for c in cards if c["is_mastered"])

    reviewed = [c for c in cards if c["reviews_count"] > 0]
    avg_retention = (
        round(sum(c["retrievability_pct"] for c in reviewed) / len(reviewed), 1)
        if reviewed
        else 100.0
    )

    # 14-day review forecast
    forecast: List[Dict[str, Any]] = []
    today_date = now.date()
    for offset in range(14):
        day = today_date + timedelta(days=offset)
        cnt = 0
        for c in cards:
            dt = _parse_iso(c["next_review_at"])
            if not dt:
                continue
            if offset == 0 and dt.date() <= day:
                cnt += 1
            elif offset > 0 and dt.date() == day:
                cnt += 1
        forecast.append({"date": day.isoformat(), "due": cnt})

    # Exam-date pacing from user profile
    user_row = conn.execute("SELECT exam_date FROM users WHERE id = ?", (user_id,)).fetchone()
    days_until_exam = 30
    if user_row and user_row["exam_date"]:
        try:
            exam_dt = datetime.fromisoformat(str(user_row["exam_date"])[:10]).date()
            days_until_exam = max(1, (exam_dt - today_date).days)
        except Exception:
            days_until_exam = 30

    effective_days = max(1, days_until_exam - 7)
    recommended_new = min(60, math.ceil(new_cnt / effective_days)) if new_cnt > 0 else 0

    return {
        "total": total,
        "due_today": due,
        "new_count": new_cnt,
        "leeches_count": leeches,
        "mastered_count": mastered,
        "avg_retention_pct": avg_retention,
        "days_until_exam": days_until_exam,
        "recommended_new_per_day": recommended_new,
        "forecast_14d": forecast,
    }
