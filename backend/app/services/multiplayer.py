from __future__ import annotations

import json
import random
import sqlite3
import string
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .fun_vocab_pack import generate_fun_word_pack
from .scoring import get_scoring_overview
from .wordbooks import get_wordbook_by_id, get_wordbook_words

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _gen_code(length: int = 6) -> str:
    return "".join(random.choices(CODE_CHARS, k=length))


def _build_word_battle_questions(
    topic: str,
    count: int = 8,
    wordbook_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    words: List[Dict[str, Any]] = []
    if wordbook_id and get_wordbook_by_id(wordbook_id):
        wb_data = get_wordbook_words(wordbook_id)
        pool = list(wb_data.get("words") or [])
        random.shuffle(pool)
        words = pool[: max(12, count + 4)]
    if len(words) < 4:
        pack = generate_fun_word_pack(topic or "AI & Tech", count=max(6, min(10, count)))
        words = pack.get("words") or []
    questions: List[Dict[str, Any]] = []
    for idx, w in enumerate(words[:count]):
        correct_word = str(w.get("word") or "").strip()
        meaning = str(w.get("meaning") or w.get("meaning_en") or correct_word).strip()
        distractors = [
            str(x.get("word") or "").strip()
            for x in words
            if str(x.get("word") or "").strip().lower() != correct_word.lower()
        ]
        random.shuffle(distractors)
        opts = [correct_word] + distractors[:3]
        while len(opts) < 4:
            opts.append(f"option{len(opts) + 1}")
        random.shuffle(opts)
        letters = ["A", "B", "C", "D"]
        correct_letter = letters[opts.index(correct_word)]
        questions.append(
            {
                "index": idx,
                "prompt": f"Choose the English word for: {meaning}",
                "sub_hint": str(w.get("pos") or ""),
                "options": {letters[i]: opts[i] for i in range(4)},
                "answer": correct_letter,
                "answer_text": correct_word,
                "explanation": f"{correct_word}: {meaning}. Example: {w.get('example') or ''}".strip(),
            }
        )
    return questions


def _build_mcq_duel_questions(conn: sqlite3.Connection, section_hint: str = "reading", count: int = 5) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT id, title, payload_json FROM exams ORDER BY created_at DESC LIMIT 5").fetchall()
    pool: List[Dict[str, Any]] = []
    want_listening = "listen" in (section_hint or "").lower()

    for r in rows:
        try:
            payload = json.loads(r["payload_json"])
        except Exception:
            continue
        sections = payload.get("sections") or {}
        if want_listening:
            l_sec = sections.get("listening") or {}
            for sub_key in ("section_a", "section_b", "section_c"):
                for unit in (l_sec.get(sub_key) or []):
                    for q in (unit.get("questions") or []):
                        opts = q.get("options") or {}
                        ans = str(q.get("answer") or "A").strip().upper()
                        if len(opts) >= 4 and ans in opts:
                            pool.append(
                                {
                                    "prompt": f"[Listening Q{q.get('number')}] {q.get('question') or q.get('prompt') or 'Select the best answer from the audio.'}",
                                    "sub_hint": f"Listening · {unit.get('title') or sub_key.upper()}",
                                    "options": {k: str(v) for k, v in list(opts.items())[:4]},
                                    "answer": ans,
                                    "answer_text": str(opts.get(ans, "")),
                                    "explanation": str(q.get("explanation") or "Review the key transition cue in the audio."),
                                }
                            )
        else:
            r_sec = sections.get("reading") or {}
            for passage in (r_sec.get("section_c") or r_sec.get("careful_reading") or []):
                for q in (passage.get("questions") or []):
                    opts = q.get("options") or {}
                    ans = str(q.get("answer") or "A").strip().upper()
                    if len(opts) >= 4 and ans in opts:
                        pool.append(
                            {
                                "prompt": f"[Reading C Q{q.get('number')}] {q.get('question') or q.get('prompt')}",
                                "sub_hint": str(passage.get("title") or "CET-6 Careful Reading"),
                                "options": {k: str(v) for k, v in list(opts.items())[:4]},
                                "answer": ans,
                                "answer_text": str(opts.get(ans, "")),
                                "explanation": str(q.get("explanation") or "Locate the exact evidence sentence in the passage."),
                            }
                        )

    if len(pool) < count:
        # Fallback to word battle questions if exam pool is sparse
        return _build_word_battle_questions("CET-6 Academic Core", count=count)

    random.shuffle(pool)
    selected = pool[:count]
    for i, item in enumerate(selected):
        item["index"] = i
    return selected


def _advance_bot_players(conn: sqlite3.Connection, room: sqlite3.Row, total_q: int) -> None:
    if room["status"] != "active" or not room["started_at"]:
        return
    try:
        started = datetime.fromisoformat(room["started_at"])
    except Exception:
        return
    elapsed = max(0.0, (datetime.now(timezone.utc) - started).total_seconds())
    bot_rows = conn.execute(
        "SELECT * FROM mp_room_players WHERE room_code = ? AND is_bot = 1",
        (room["code"],),
    ).fetchall()
    for bot in bot_rows:
        target_answered = min(total_q, int(elapsed // 4.5))
        cur_ans = int(bot["answered_count"] or 0)
        if target_answered > cur_ans:
            score = int(bot["score"] or 0)
            correct = int(bot["correct_count"] or 0)
            streak = int(bot["streak"] or 0)
            for q_step in range(cur_ans, target_answered):
                # Deterministic-ish ~75% bot accuracy
                is_right = (hash(f"{room['code']}-{bot['user_id']}-{q_step}") % 4) != 0
                if is_right:
                    streak += 1
                    correct += 1
                    score += 120 + min(3, streak) * 15
                else:
                    streak = 0
            finished = 1 if target_answered >= total_q else 0
            conn.execute(
                """
                UPDATE mp_room_players
                SET score = ?, correct_count = ?, answered_count = ?, streak = ?, finished = ?
                WHERE room_code = ? AND user_id = ?
                """,
                (score, correct, target_answered, streak, finished, room["code"], bot["user_id"]),
            )
    conn.commit()


def _serialize_room(conn: sqlite3.Connection, code: str, viewer_user_id: str) -> Dict[str, Any]:
    room = conn.execute("SELECT * FROM mp_rooms WHERE code = ?", (code.upper(),)).fetchone()
    if not room:
        raise ValueError(f"Room '{code}' not found")
    questions = json.loads(room["questions_json"] or "[]")
    _advance_bot_players(conn, room, len(questions))

    players_rows = conn.execute(
        """
        SELECT user_id, display_name, is_bot, score, correct_count, answered_count, streak, finished, answers_json
        FROM mp_room_players
        WHERE room_code = ?
        ORDER BY score DESC, correct_count DESC, joined_at ASC
        """,
        (room["code"],),
    ).fetchall()

    players = []
    my_answers: Dict[str, Any] = {}
    all_finished = len(players_rows) > 0
    for rank, p in enumerate(players_rows, start=1):
        if not int(p["finished"] or 0):
            all_finished = False
        if p["user_id"] == viewer_user_id:
            try:
                my_answers = json.loads(p["answers_json"] or "{}")
            except Exception:
                my_answers = {}
        players.append(
            {
                "rank": rank,
                "user_id": p["user_id"],
                "display_name": p["display_name"],
                "is_bot": bool(p["is_bot"]),
                "score": int(p["score"] or 0),
                "correct_count": int(p["correct_count"] or 0),
                "answered_count": int(p["answered_count"] or 0),
                "streak": int(p["streak"] or 0),
                "finished": bool(p["finished"]),
            }
        )

    status = room["status"]
    if status == "active" and all_finished:
        status = "finished"
        conn.execute("UPDATE mp_rooms SET status = 'finished' WHERE code = ?", (room["code"],))
        conn.commit()

    # Hide answers for unanswered questions while active
    safe_questions = []
    for q in questions:
        idx_key = str(q["index"])
        answered = idx_key in my_answers or status == "finished"
        safe_q = {
            "index": q["index"],
            "prompt": q["prompt"],
            "sub_hint": q.get("sub_hint", ""),
            "options": q["options"],
        }
        if answered:
            safe_q["answer"] = q["answer"]
            safe_q["answer_text"] = q.get("answer_text", "")
            safe_q["explanation"] = q.get("explanation", "")
        safe_questions.append(safe_q)

    return {
        "code": room["code"],
        "mode": room["mode"],
        "topic": room["topic"],
        "host_user_id": room["host_user_id"],
        "status": status,
        "round_seconds": int(room["round_seconds"] or 15),
        "total_questions": len(questions),
        "created_at": room["created_at"],
        "started_at": room["started_at"],
        "players": players,
        "questions": safe_questions,
        "my_answers": my_answers,
    }


def create_room(
    conn: sqlite3.Connection,
    user_id: str,
    display_name: str,
    mode: str = "word_battle",
    topic: str = "AI & Tech",
    include_bot: bool = True,
    wordbook_id: Optional[str] = None,
) -> Dict[str, Any]:
    clean_mode = "mcq_duel" if mode == "mcq_duel" else "word_battle"
    wb = get_wordbook_by_id(wordbook_id) if wordbook_id else None
    default_topic = (
        "Reading C Speed Duel"
        if clean_mode == "mcq_duel"
        else (wb["name"] if wb else "AI & Tech")
    )
    clean_topic = (wb["name"] if (wb and clean_mode == "word_battle") else (topic or default_topic)).strip()[:100]
    questions = (
        _build_mcq_duel_questions(conn, section_hint=clean_topic, count=5)
        if clean_mode == "mcq_duel"
        else _build_word_battle_questions(clean_topic, count=8, wordbook_id=wordbook_id)
    )

    code = _gen_code(6)
    while conn.execute("SELECT 1 FROM mp_rooms WHERE code = ?", (code,)).fetchone():
        code = _gen_code(6)
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO mp_rooms (code, mode, topic, host_user_id, status, questions_json, round_seconds, created_at, started_at)
        VALUES (?, ?, ?, ?, 'waiting', ?, ?, ?, '')
        """,
        (code, clean_mode, clean_topic, user_id, json.dumps(questions, ensure_ascii=False), 18 if clean_mode == "mcq_duel" else 12, now),
    )
    conn.execute(
        """
        INSERT INTO mp_room_players (room_code, user_id, display_name, is_bot, joined_at)
        VALUES (?, ?, ?, 0, ?)
        """,
        (code, user_id, (display_name or "Player").strip()[:40], now),
    )
    if include_bot:
        conn.execute(
            """
            INSERT INTO mp_room_players (room_code, user_id, display_name, is_bot, joined_at)
            VALUES (?, ?, 'CET-6 Bot Rival', 1, ?)
            """,
            (code, f"bot-{code.lower()}", now),
        )
    conn.commit()
    return _serialize_room(conn, code, user_id)


def list_open_rooms(conn: sqlite3.Connection, limit: int = 12) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT r.code, r.mode, r.topic, r.status, r.created_at,
               (SELECT COUNT(*) FROM mp_room_players p WHERE p.room_code = r.code) AS player_count
        FROM mp_rooms r
        ORDER BY r.created_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def join_room(conn: sqlite3.Connection, code: str, user_id: str, display_name: str) -> Dict[str, Any]:
    norm_code = code.strip().upper()
    room = conn.execute("SELECT * FROM mp_rooms WHERE code = ?", (norm_code,)).fetchone()
    if not room:
        raise ValueError(f"Room '{norm_code}' not found")
    existing = conn.execute(
        "SELECT 1 FROM mp_room_players WHERE room_code = ? AND user_id = ?",
        (norm_code, user_id),
    ).fetchone()
    if not existing:
        count = conn.execute("SELECT COUNT(*) AS c FROM mp_room_players WHERE room_code = ?", (norm_code,)).fetchone()["c"]
        if count >= 8:
            raise ValueError("Room is full (max 8 players)")
        conn.execute(
            """
            INSERT INTO mp_room_players (room_code, user_id, display_name, is_bot, joined_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (norm_code, user_id, (display_name or "Player").strip()[:40], _now_iso()),
        )
        conn.commit()
    return _serialize_room(conn, norm_code, user_id)


def start_room(conn: sqlite3.Connection, code: str, user_id: str) -> Dict[str, Any]:
    norm_code = code.strip().upper()
    room = conn.execute("SELECT * FROM mp_rooms WHERE code = ?", (norm_code,)).fetchone()
    if not room:
        raise ValueError(f"Room '{norm_code}' not found")
    if room["status"] == "waiting":
        conn.execute(
            "UPDATE mp_rooms SET status = 'active', started_at = ? WHERE code = ?",
            (_now_iso(), norm_code),
        )
        conn.commit()
    return _serialize_room(conn, norm_code, user_id)


def get_room_state(conn: sqlite3.Connection, code: str, user_id: str) -> Dict[str, Any]:
    return _serialize_room(conn, code, user_id)


def submit_room_answer(
    conn: sqlite3.Connection,
    code: str,
    user_id: str,
    question_index: int,
    choice: str,
    elapsed_ms: int = 5000,
) -> Dict[str, Any]:
    norm_code = code.strip().upper()
    room = conn.execute("SELECT * FROM mp_rooms WHERE code = ?", (norm_code,)).fetchone()
    if not room:
        raise ValueError(f"Room '{norm_code}' not found")
    if room["status"] == "waiting":
        conn.execute("UPDATE mp_rooms SET status = 'active', started_at = ? WHERE code = ?", (_now_iso(), norm_code))
    player = conn.execute(
        "SELECT * FROM mp_room_players WHERE room_code = ? AND user_id = ?",
        (norm_code, user_id),
    ).fetchone()
    if not player:
        raise ValueError("Join the room before submitting answers")

    questions = json.loads(room["questions_json"] or "[]")
    if question_index < 0 or question_index >= len(questions):
        raise ValueError("Invalid question_index")
    q = questions[question_index]
    answers = json.loads(player["answers_json"] or "{}")
    idx_key = str(question_index)

    if idx_key in answers:
        return {
            "already_answered": True,
            "is_correct": answers[idx_key]["is_correct"],
            "points_earned": 0,
            "correct_answer": q["answer"],
            "explanation": q.get("explanation", ""),
            "room": _serialize_room(conn, norm_code, user_id),
        }

    norm_choice = (choice or "").strip().upper()
    is_correct = norm_choice == str(q["answer"]).upper()
    streak = (int(player["streak"] or 0) + 1) if is_correct else 0
    speed_bonus = max(0, min(60, int((15000 - max(0, elapsed_ms)) / 250))) if is_correct else 0
    mult = 3 if streak >= 5 else (2 if streak >= 3 else 1)
    points_earned = (100 + speed_bonus) * mult if is_correct else 0

    answers[idx_key] = {
        "choice": norm_choice,
        "is_correct": is_correct,
        "points": points_earned,
    }
    new_score = int(player["score"] or 0) + points_earned
    new_correct = int(player["correct_count"] or 0) + (1 if is_correct else 0)
    new_answered = len(answers)
    finished = 1 if new_answered >= len(questions) else 0

    conn.execute(
        """
        UPDATE mp_room_players
        SET score = ?, correct_count = ?, answered_count = ?, streak = ?, answers_json = ?, finished = ?
        WHERE room_code = ? AND user_id = ?
        """,
        (new_score, new_correct, new_answered, streak, json.dumps(answers), finished, norm_code, user_id),
    )
    conn.commit()
    return {
        "already_answered": False,
        "is_correct": is_correct,
        "points_earned": points_earned,
        "correct_answer": q["answer"],
        "explanation": q.get("explanation", ""),
        "room": _serialize_room(conn, norm_code, user_id),
    }


# ---------- Async "Beat My Score" Challenges ----------


def create_async_challenge(
    conn: sqlite3.Connection,
    user_id: str,
    display_name: str,
    mode: str = "word_battle",
    topic: str = "AI & Tech",
    wordbook_id: Optional[str] = None,
) -> Dict[str, Any]:
    clean_mode = "mcq_duel" if mode == "mcq_duel" else "word_battle"
    wb = get_wordbook_by_id(wordbook_id) if wordbook_id else None
    clean_topic = (wb["name"] if (wb and clean_mode == "word_battle") else (topic or "AI & Tech")).strip()[:100]
    questions = (
        _build_mcq_duel_questions(conn, section_hint=clean_topic, count=5)
        if clean_mode == "mcq_duel"
        else _build_word_battle_questions(clean_topic, count=8, wordbook_id=wordbook_id)
    )
    code = _gen_code(6)
    while conn.execute("SELECT 1 FROM mp_challenges WHERE code = ?", (code,)).fetchone():
        code = _gen_code(6)
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO mp_challenges (code, creator_user_id, creator_name, mode, topic, questions_json, attempts_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, '[]', ?)
        """,
        (code, user_id, (display_name or "Challenger").strip()[:40], clean_mode, clean_topic, json.dumps(questions, ensure_ascii=False), now),
    )
    conn.commit()
    return get_async_challenge(conn, code)


def get_async_challenge(conn: sqlite3.Connection, code: str) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM mp_challenges WHERE code = ?", (code.strip().upper(),)).fetchone()
    if not row:
        raise ValueError(f"Challenge '{code}' not found")
    questions = json.loads(row["questions_json"] or "[]")
    attempts = json.loads(row["attempts_json"] or "[]")
    attempts.sort(key=lambda a: (-int(a.get("score", 0)), -int(a.get("accuracy", 0))))
    return {
        "code": row["code"],
        "creator_name": row["creator_name"],
        "mode": row["mode"],
        "topic": row["topic"],
        "total_questions": len(questions),
        "questions": [
            {
                "index": q["index"],
                "prompt": q["prompt"],
                "sub_hint": q.get("sub_hint", ""),
                "options": q["options"],
            }
            for q in questions
        ],
        "attempts": attempts[:20],
        "created_at": row["created_at"],
    }


def submit_async_challenge(
    conn: sqlite3.Connection,
    code: str,
    user_id: str,
    display_name: str,
    answers: Dict[str, str],
    duration_sec: int = 30,
) -> Dict[str, Any]:
    norm_code = code.strip().upper()
    row = conn.execute("SELECT * FROM mp_challenges WHERE code = ?", (norm_code,)).fetchone()
    if not row:
        raise ValueError(f"Challenge '{norm_code}' not found")
    questions = json.loads(row["questions_json"] or "[]")
    correct = 0
    review = []
    for q in questions:
        idx_key = str(q["index"])
        picked = str(answers.get(idx_key) or "").strip().upper()
        ok = picked == str(q["answer"]).upper()
        if ok:
            correct += 1
        review.append(
            {
                "index": q["index"],
                "picked": picked,
                "answer": q["answer"],
                "is_correct": ok,
                "explanation": q.get("explanation", ""),
            }
        )
    accuracy = round((correct / max(1, len(questions))) * 100)
    speed_bonus = max(0, min(150, (90 - max(5, int(duration_sec))) * 2)) if correct > 0 else 0
    score = correct * 120 + speed_bonus

    attempts = json.loads(row["attempts_json"] or "[]")
    attempts.append(
        {
            "user_id": user_id,
            "display_name": (display_name or "Player").strip()[:40],
            "score": score,
            "correct": correct,
            "total": len(questions),
            "accuracy": accuracy,
            "duration_sec": int(duration_sec),
            "submitted_at": _now_iso(),
        }
    )
    attempts.sort(key=lambda a: (-int(a.get("score", 0)), -int(a.get("accuracy", 0))))
    conn.execute(
        "UPDATE mp_challenges SET attempts_json = ? WHERE code = ?",
        (json.dumps(attempts[:50], ensure_ascii=False), norm_code),
    )
    conn.commit()
    return {
        "score": score,
        "correct": correct,
        "total": len(questions),
        "accuracy": accuracy,
        "review": review,
        "challenge": get_async_challenge(conn, norm_code),
    }


# ---------- Study Squads & Weekly Leaderboard ----------


def create_squad(
    conn: sqlite3.Connection,
    user_id: str,
    display_name: str,
    name: str,
    weekly_goal_points: int = 1000,
) -> Dict[str, Any]:
    clean_name = (name or "CET-6 Study Squad").strip()[:60]
    goal = max(200, min(50000, int(weekly_goal_points or 1000)))
    code = _gen_code(6)
    while conn.execute("SELECT 1 FROM mp_squads WHERE code = ?", (code,)).fetchone():
        code = _gen_code(6)
    now = _now_iso()
    conn.execute(
        "INSERT INTO mp_squads (code, name, owner_user_id, weekly_goal_points, created_at) VALUES (?, ?, ?, ?, ?)",
        (code, clean_name, user_id, goal, now),
    )
    conn.execute(
        "INSERT INTO mp_squad_members (squad_code, user_id, display_name, joined_at) VALUES (?, ?, ?, ?)",
        (code, user_id, (display_name or "Captain").strip()[:40], now),
    )
    conn.commit()
    return get_leaderboard_and_squads(conn, user_id)


def join_squad(conn: sqlite3.Connection, code: str, user_id: str, display_name: str) -> Dict[str, Any]:
    norm_code = code.strip().upper()
    sq = conn.execute("SELECT 1 FROM mp_squads WHERE code = ?", (norm_code,)).fetchone()
    if not sq:
        raise ValueError(f"Squad '{norm_code}' not found")
    conn.execute(
        """
        INSERT OR IGNORE INTO mp_squad_members (squad_code, user_id, display_name, joined_at)
        VALUES (?, ?, ?, ?)
        """,
        (norm_code, user_id, (display_name or "Member").strip()[:40], _now_iso()),
    )
    conn.commit()
    return get_leaderboard_and_squads(conn, user_id)


def get_leaderboard_and_squads(conn: sqlite3.Connection, viewer_user_id: str) -> Dict[str, Any]:
    users = conn.execute("SELECT id, name, target_score FROM users LIMIT 50").fetchall()
    board: List[Dict[str, Any]] = []
    seen_ids = set()

    for u in users:
        uid = u["id"]
        seen_ids.add(uid)
        ov = get_scoring_overview(conn, uid)
        arena_row = conn.execute(
            "SELECT COALESCE(SUM(score), 0) AS s, COUNT(*) AS games FROM mp_room_players WHERE user_id = ? AND is_bot = 0",
            (uid,),
        ).fetchone()
        arena_pts = int(arena_row["s"] or 0) if arena_row else 0
        weekly_pts = int(ov["summary"]["points_7d"]) + arena_pts
        board.append(
            {
                "user_id": uid,
                "display_name": u["name"] or uid,
                "weekly_points": weekly_pts,
                "total_points": int(ov["summary"]["total_points"]) + arena_pts,
                "arena_points": arena_pts,
                "arena_games": int(arena_row["games"] or 0) if arena_row else 0,
                "level": ov["summary"]["level"],
                "is_me": uid == viewer_user_id,
            }
        )

    if viewer_user_id not in seen_ids:
        ov = get_scoring_overview(conn, viewer_user_id)
        board.append(
            {
                "user_id": viewer_user_id,
                "display_name": "You",
                "weekly_points": int(ov["summary"]["points_7d"]),
                "total_points": int(ov["summary"]["total_points"]),
                "arena_points": 0,
                "arena_games": 0,
                "level": ov["summary"]["level"],
                "is_me": True,
            }
        )

    board.sort(key=lambda x: (-x["weekly_points"], -x["total_points"]))
    for i, item in enumerate(board, start=1):
        item["rank"] = i

    points_by_user = {b["user_id"]: b["weekly_points"] for b in board}
    my_squads_rows = conn.execute(
        """
        SELECT s.code, s.name, s.weekly_goal_points, s.created_at
        FROM mp_squads s
        JOIN mp_squad_members m ON m.squad_code = s.code
        WHERE m.user_id = ?
        ORDER BY s.created_at DESC
        """,
        (viewer_user_id,),
    ).fetchall()

    squads = []
    for sq in my_squads_rows:
        members = conn.execute(
            "SELECT user_id, display_name FROM mp_squad_members WHERE squad_code = ?",
            (sq["code"],),
        ).fetchall()
        member_list = [
            {
                "user_id": m["user_id"],
                "display_name": m["display_name"],
                "weekly_points": points_by_user.get(m["user_id"], 0),
            }
            for m in members
        ]
        team_points = sum(m["weekly_points"] for m in member_list)
        goal = max(1, int(sq["weekly_goal_points"] or 1000))
        squads.append(
            {
                "code": sq["code"],
                "name": sq["name"],
                "weekly_goal_points": goal,
                "team_points": team_points,
                "progress_pct": min(100, round((team_points / goal) * 100)),
                "members": member_list,
            }
        )

    return {
        "leaderboard": board[:25],
        "squads": squads,
    }
