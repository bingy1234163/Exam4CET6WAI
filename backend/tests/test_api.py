"""Integration tests for Exam4CET6WAI FastAPI backend (Iter 1 MVP)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.db import init_db
from backend.app.main import app


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_exam4cet6wai.db"
    os.environ["EXAM4CET6WAI_DB_PATH"] = str(db_file)
    init_db(db_file)
    with TestClient(app) as tc:
        yield tc
    os.environ.pop("EXAM4CET6WAI_DB_PATH", None)


def test_health_and_profile(client: TestClient):
    assert client.get("/api/health").json()["status"] == "ok"
    prof = client.get("/api/profile").json()
    assert prof["target_score"] == 425
    assert prof["persona_version"] == "V1_CRAMMER"

    updated = client.put("/api/profile", json={"target_score": 500, "avg_daily_minutes": 60}).json()
    assert updated["target_score"] == 500
    assert updated["avg_daily_minutes"] == 60


def test_pdca_roi_and_plan_lifecycle(client: TestClient):
    roi = client.get("/api/pdca/roi").json()
    assert roi["next_focus_area"]["expected_gain_pts"] > 0
    assert roi["milestone"]["next_level_target"] >= 425
    assert len(roi["selected_materials"]) == 3

    plan = client.get("/api/plan").json()
    assert plan["days_remaining"] >= 1
    assert len(plan["tasks"]) >= 4
    first_id = plan["tasks"][0]["id"]
    patched = client.patch(f"/api/plan/tasks/{first_id}", json={"completed": True}).json()
    assert patched["completed_count"] == 1


def test_analytics_history_comparison_and_drilldown(client: TestClient):
    scores = client.get("/api/analytics/scores").json()
    assert len(scores["timeline"]) >= 3
    assert len(scores["section_comparison"]) == 4
    assert len(scores["pacing"]) == 2

    drill = client.get("/api/analytics/drilldown", params={"section": "listening"}).json()
    assert drill["count"] >= 1
    assert "micro-drill" in drill["suggested_chat_prompt"].lower()


def test_exam_mcq_writing_translation_and_mistakes(client: TestClient):
    exams = client.get("/api/exams").json()["exams"]
    assert len(exams) >= 1
    exam_id = exams[0]["id"]

    res = client.post(
        "/api/practice/submit-mcq",
        json={"exam_id": exam_id, "section": "listening", "subsection": "listening.long_conversations", "answers": {"1": "A", "2": "Z"}, "duration_sec": 90},
    ).json()
    assert res["total_graded"] == 2
    assert res["correct_count"] == 1

    writing = client.post(
        "/api/practice/grade-writing",
        json={
            "exam_id": exam_id,
            "prompt": "Discuss AI tutoring tools on university campuses.",
            "essay_text": (
                "Artificial intelligence tutoring tools have rapidly transformed university learning. "
                "However, students must balance automated assistance with independent critical thinking. "
                "Moreover, structured practice helps learners identify weaknesses efficiently. "
                "Therefore, universities should adopt clear guidelines."
            ),
            "target_band": 425,
        },
    ).json()
    assert 0 < writing["score_106_5"] <= 106.5
    assert len(writing["diffs"]) >= 1

    trans = client.post(
        "/api/practice/grade-translation",
        json={
            "exam_id": exam_id,
            "source_chinese": "近年来，中国高校不断推进绿色低碳校园建设。",
            "translation_text": "In recent years, Chinese universities have continuously promoted green and low-carbon campus construction.",
            "reference_english": "In recent years, universities across China have continuously strengthened green, low-carbon campus construction.",
        },
    ).json()
    assert 0 < trans["score_106_5"] <= 106.5


def test_vocab_srs_and_mistake_mastery(client: TestClient):
    created = client.post(
        "/api/vocab",
        json={"word": "calibration", "meaning": "校准", "source_sentence": "Sensor calibration improves accuracy.", "section": "listening"},
    ).json()
    assert created["status"] == "saved"
    reviewed = client.post(f"/api/vocab/{created['id']}/review", json={"rating": "good"}).json()
    assert reviewed["interval_days"] >= 2.0

    mistakes = client.get("/api/mistakes", params={"mastered": False}).json()["mistakes"]
    mk = mistakes[0]
    r1 = client.post(f"/api/mistakes/{mk['id']}/redrill", json={"selected_answer": mk["correct_answer"]}).json()
    assert r1["is_correct"] is True
    r2 = client.post(f"/api/mistakes/{mk['id']}/redrill", json={"selected_answer": mk["correct_answer"]}).json()
    assert r2["mastered"] is True


def test_context_aware_chat_widgets_and_audio(client: TestClient):
    resp_audio = client.post(
        "/api/chat/message",
        json={
            "message": "Replay the lecture audio where the speaker explains the limitation",
            "context": {"active_tab": "listening", "section": "listening", "question_number": 16},
            "voice_mode": True,
        },
    ).json()
    widget_types = [w["type"] for w in resp_audio["widgets"]]
    assert "listening_clip" in widget_types
    assert resp_audio["audio_clip"] is not None

    resp_roi = client.post(
        "/api/chat/message",
        json={
            "message": "What is my highest ROI focus and next target?",
            "context": {"active_tab": "dashboard"},
        },
    ).json()
    assert "pdca_roi_card" in [w["type"] for w in resp_roi["widgets"]]

    history = client.get("/api/chat/history").json()["messages"]
    assert len(history) >= 4


def test_audio_tts_endpoint(client: TestClient):
    res = client.post(
        "/api/audio/tts",
        json={"text": "Welcome to CET-6 listening practice.", "base_wpm": 160},
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith(("audio/mp4", "audio/mpeg", "audio/wav"))
    assert len(res.content) > 1000


def test_per_tester_session_isolation(client: TestClient):
    h_alice = {"X-Session-Id": "tester-alice-01"}
    h_bob = {"X-Session-Id": "tester-bob-02"}

    # Alice updates her target score to 550 and saves a unique word
    p_alice = client.put("/api/profile", json={"name": "Alice", "target_score": 550}, headers=h_alice).json()
    assert p_alice["id"] == "tester-alice-01"
    assert p_alice["target_score"] == 550
    client.post(
        "/api/vocab",
        json={"word": "ubiquitous", "source_sentence": "Sensors are ubiquitous.", "section": "reading"},
        headers=h_alice,
    )

    # Bob has his own independent default profile (425) and does NOT see Alice's word
    p_bob = client.get("/api/profile", headers=h_bob).json()
    assert p_bob["id"] == "tester-bob-02"
    assert p_bob["target_score"] == 425
    bob_words = [c["word"] for c in client.get("/api/vocab", headers=h_bob).json()["cards"]]
    assert "ubiquitous" not in bob_words
    alice_words = [c["word"] for c in client.get("/api/vocab", headers=h_alice).json()["cards"]]
    assert "ubiquitous" in alice_words


def test_audio_voices_and_dialogue_cast(client: TestClient):
    from backend.app.services.tts import infer_dialogue_cast

    voices = client.get("/api/audio/voices").json()["voices"]
    ids = {v["id"] for v in voices}
    assert {"helen", "arthur", "john", "clara", "anna", "peter", "mia", "morgan"}.issubset(ids)

    dialog = (
        "M: Professor Lin, I am an undergraduate student applying for the summer fellowship.\n"
        "W: Thanks for stopping by, David. Let's review your research proposal."
    )
    cast = infer_dialogue_cast(dialog)
    assert cast["M"] == "peter"
    assert cast["W"] == "clara"
    assert cast["M"] != cast["W"]

    tts_res = client.post(
        "/api/audio/tts",
        json={"text": dialog, "base_wpm": 160, "voice_preset": "helen", "dialogue_mode": True},
    )
    assert tts_res.status_code == 200
    assert "X-Dialogue-Cast" in tts_res.headers


def test_listening_chat_priority_evidence(client: TestClient):
    exam = client.get("/api/exams/cet6-mock-demo-001").json()
    lec = exam["payload"]["sections"]["listening"]["lectures"][0]
    qs = lec["questions"]
    assert len(qs) >= 2
    target_q = qs[-1]["number"]

    resp = client.post(
        "/api/chat/message",
        json={
            "message": f"Replay the evidence for Q{target_q} and explain the answer.",
            "context": {
                "active_tab": "listening",
                "exam_id": "cet6-mock-demo-001",
                "section": "listening",
                "subsection": "listening.lectures",
                "question_number": target_q,
                "audio_item_id": lec["id"],
                "audio_title": lec["title"],
                "audio_script": lec["script"],
            },
            "voice_mode": True,
        },
    ).json()

    clip_widgets = [w for w in resp["widgets"] if w["type"] == "listening_clip"]
    assert len(clip_widgets) == 1
    payload = clip_widgets[0]["payload"]
    assert payload["focused_question"]["question_number"] == target_q
    assert len(payload["evidence_items"]) == len(qs)
    focused_line = payload["script_lines"][payload["focus_line_index"]]["text"]
    assert resp["audio_clip"]["text"] == focused_line

