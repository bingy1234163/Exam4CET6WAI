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


def test_area_pdca_summary(client):
    for area in ("listening", "reading", "writing"):
        res = client.get(f"/api/pdca/area/{area}")
        assert res.status_code == 200
        body = res.json()
        assert body["area"] == area
        assert len(body["pdca_steps"]) == 4
        assert body["priority_subsection"]["methodology"]["title"]
        assert len(body["priority_subsection"]["methodology"]["steps"]) >= 2


def test_full_mock_exam_pdca_report(client):
    exam = client.get("/api/exams/cet6-mock-demo-001").json()
    sections = exam["payload"]["sections"]
    mcq_answers = {}
    for sub in ("long_conversations", "passages", "lectures"):
        for item in sections["listening"].get(sub, []):
            for q in item.get("questions", []):
                mcq_answers[str(q["number"])] = q["answer"]
    # Intentionally miss one reading question so Mistake Book logs it
    first_rc_q = sections["reading_c_careful"]["passages"][0]["questions"][0]
    wrong = "B" if first_rc_q["answer"] != "B" else "A"
    mcq_answers[str(first_rc_q["number"])] = wrong

    res = client.post(
        "/api/mock/submit",
        json={
            "exam_id": "cet6-mock-demo-001",
            "mcq_answers": mcq_answers,
            "essay_text": (
                "Although digital tools streamline university coursework, students must still cultivate "
                "independent analytical judgment. Moreover, balanced study habits ensure steady progress "
                "toward long-term academic excellence and critical thinking."
            ),
            "translation_text": (
                "In recent years, Chinese universities have steadily promoted green campus initiatives "
                "to reduce energy consumption and encourage sustainable student lifestyles."
            ),
            "duration_sec": 3600,
            "mode": "flexible",
        },
    )
    assert res.status_code == 200
    report = res.json()
    assert report["analysis"]["total_score"] > 0
    assert len(report["analysis"]["section_breakdown"]) == 4
    assert report["analysis"]["missed_logged"] >= 1
    assert len(report["priority"]) >= 3
    assert len(report["suggested_materials"]) >= 2
    assert len(report["methodologies"]) >= 3
    assert report["methodologies"][0]["methodology"]["title"]
    assert report["target"]["milestone"]["next_level_target"] > report["analysis"]["total_score"]
    assert report["target"]["milestone"]["final_target"] >= 425


def test_area_scoped_chat_history_and_retention_pruning(client):
    from datetime import datetime, timedelta, timezone
    from backend.app.db import get_conn

    headers = {"X-Session-Id": "chat-scope-test"}
    # Send 3 chats in listening and 1 chat in writing
    for i in range(1, 4):
        r = client.post(
            "/api/chat/message",
            headers=headers,
            json={
                "message": f"Listening question #{i}",
                "context": {"active_tab": "listening", "section": "listening"},
                "voice_mode": False,
            },
        )
        assert r.status_code == 200

    rw = client.post(
        "/api/chat/message",
        headers=headers,
        json={
            "message": "Writing thesis help",
            "context": {"active_tab": "writing", "section": "writing"},
            "voice_mode": False,
        },
    )
    assert rw.status_code == 200

    # Listening history defaults to last 2 chats (4 messages) while keeping all 3 titles
    hl = client.get("/api/chat/history?active_tab=listening", headers=headers).json()
    assert hl["retention_days"] == 30
    assert hl["total_chats"] == 3
    assert len(hl["messages"]) == 4
    assert len(hl["history_titles"]) == 3
    assert "Listening question #3" in hl["history_titles"][0]["title"]

    # Writing history is isolated from listening
    hw = client.get("/api/chat/history?active_tab=writing", headers=headers).json()
    assert hw["total_chats"] == 1
    assert all("Listening question #" not in m["content"] for m in hw["messages"])

    # Backdate one listening exchange to 45 days ago and confirm auto-deletion beyond 30-day limit
    old_ts = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE chat_messages SET created_at = ? WHERE user_id = ? AND content = ?",
            (old_ts, "chat-scope-test", "Listening question #1"),
        )
        conn.commit()
    finally:
        conn.close()

    hl_after = client.get("/api/chat/history?active_tab=listening", headers=headers).json()
    assert all("Listening question #1" not in ex["title"] for ex in hl_after["history_titles"])

    # Update retention window via profile and confirm persisted
    prof = client.put("/api/profile", headers=headers, json={"chat_retention_days": 14}).json()
    assert prof["chat_retention_days"] == 14
    hl_14 = client.get("/api/chat/history?active_tab=listening", headers=headers).json()
    assert hl_14["retention_days"] == 14


def test_practice_similar_pool_and_grading(client: TestClient):
    headers = {"X-Session-Id": "similar-pool-test"}

    # 1. Request unseen listening lectures and verify no repeat until pool cycles
    seen = []
    for mode in ("same", "step_up", "target_error"):
        r = client.post(
            "/api/practice/similar",
            headers=headers,
            json={
                "section": "listening",
                "subsection": "listening.lectures",
                "difficulty_mode": mode,
                "current_item_id": seen[-1] if seen else None,
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["exam_id"].startswith("pool:")
        assert body["item_id"] not in seen
        seen.append(body["item_id"])

    # 4th call cycles cleanly without repeating current item
    r4 = client.post(
        "/api/practice/similar",
        headers=headers,
        json={
            "section": "listening",
            "subsection": "listening.lectures",
            "difficulty_mode": "same",
            "current_item_id": seen[-1],
        },
    )
    assert r4.status_code == 200
    assert r4.json()["pool_cycled"] is True
    assert r4.json()["item_id"] != seen[-1]

    # 2. Submit MCQ answers for a pool item and verify grading works
    first_item = r4.json()
    qs = first_item["payload"]["questions"]
    answers = {str(q["number"]): q["answer"] for q in qs}
    grade = client.post(
        "/api/practice/submit-mcq",
        headers=headers,
        json={
            "exam_id": first_item["exam_id"],
            "section": "listening",
            "subsection": "listening.lectures",
            "answers": answers,
            "duration_sec": 120,
        },
    )
    assert grade.status_code == 200
    gbody = grade.json()
    assert gbody["total_graded"] == len(qs)
    assert gbody["correct_count"] == len(qs)

    # 3. Verify Reading, Writing, and Translation pool items also resolve
    for sec, sub in [
        ("reading", "reading_c_careful"),
        ("reading", "reading_b_matching"),
        ("reading", "reading_a_banked_cloze"),
        ("writing", "writing"),
        ("translation", "translation"),
    ]:
        res = client.post(
            "/api/practice/similar",
            headers=headers,
            json={"section": sec, "subsection": sub, "difficulty_mode": "same"},
        )
        assert res.status_code == 200
        assert res.json()["payload"]


def test_mock_exam_persistence_and_attempt_drilldown(client: TestClient):
    headers = {"X-Session-Id": "mock-drilldown-test"}
    sub_res = client.post(
        "/api/mock/submit",
        headers=headers,
        json={
            "exam_id": "cet6-mock-demo-001",
            "mcq_answers": {"1": "A", "2": "B", "26": "C", "46": "D"},
            "essay_text": "Digital literacy has become essential for university students in modern society. " * 12,
            "translation_text": "High-speed rail has transformed regional connectivity across China.",
            "duration_sec": 3600,
            "mode": "flexible",
        },
    )
    assert sub_res.status_code == 200
    report = sub_res.json()
    attempt_id = report["attempt_id"]

    # Confirm mock history lists the persisted simulated exam
    hist = client.get("/api/mock/history", headers=headers)
    assert hist.status_code == 200
    ids = [a["attempt_id"] for a in hist.json()["attempts"]]
    assert attempt_id in ids

    # Confirm attempt drilldown returns the complete saved 5-part report
    detail_res = client.get(f"/api/analytics/attempts/{attempt_id}", headers=headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["mode"] == "full_mock"
    assert detail["report"] is not None
    assert detail["report"]["attempt_id"] == attempt_id
    assert len(detail["report"]["analysis"]["section_breakdown"]) == 4
    assert len(detail["report"]["priority"]) >= 1


def test_milestone_target_steps_upward_when_score_exceeds_goal():
    from backend.app.services.pdca_roi import compute_next_level_target

    high = compute_next_level_target(521, 425)
    assert high["next_level_target"] == 550
    assert high["final_target"] == 550
    assert high["score_gap"] == 29
    assert high["goal_reached"] is True

    normal = compute_next_level_target(398, 425)
    assert normal["next_level_target"] == 425
    assert normal["final_target"] == 425
    assert normal["score_gap"] == 27
    assert normal["goal_reached"] is False


def test_auth_wechat_oauth_and_rbac_permissions(client: TestClient):
    # 1. Guest mode allowed by default
    guest_headers = {"X-Session-Id": "guest-auth-test-01"}
    me_guest = client.get("/api/auth/me", headers=guest_headers)
    assert me_guest.status_code == 200
    assert me_guest.json()["user"]["role"] == "guest"
    assert me_guest.json()["user"]["authenticated"] is False

    # Guest cannot access account management or admin endpoints
    assert client.get("/api/admin/users", headers=guest_headers).status_code == 401

    # 2. Register first account (becomes admin) and claim guest data
    reg1 = client.post(
        "/api/auth/register",
        headers=guest_headers,
        json={
            "username": "bing_admin",
            "password": "password123",
            "display_name": "Bing Admin",
            "email": "bing@example.com",
            "claim_guest_data": True,
        },
    )
    assert reg1.status_code == 200
    admin_token = reg1.json()["token"]
    assert reg1.json()["user"]["role"] == "admin"
    assert "users:manage_roles" in reg1.json()["user"]["permissions"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 3. Register second account (student role) -> blocked by RBAC on admin endpoints
    reg2 = client.post(
        "/api/auth/register",
        json={"username": "student_two", "password": "password123", "display_name": "Student Two"},
    )
    assert reg2.status_code == 200
    stu_data = reg2.json()
    assert stu_data["user"]["role"] == "student"
    stu_headers = {"Authorization": f"Bearer {stu_data['token']}"}
    assert client.get("/api/admin/users", headers=stu_headers).status_code == 403

    # 4. Admin lists users & promotes student_two to teacher
    users_res = client.get("/api/admin/users", headers=admin_headers)
    assert users_res.status_code == 200
    assert len(users_res.json()["users"]) >= 2

    patch_res = client.patch(
        f"/api/admin/users/{stu_data['user']['id']}",
        headers=admin_headers,
        json={"role": "teacher"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["user"]["role"] == "teacher"
    assert "content:manage" in patch_res.json()["user"]["permissions"]

    # 5. WeChat OAuth flow (sandbox) + link Google to existing account
    start_wx = client.get("/api/auth/oauth/wechat/start")
    assert start_wx.status_code == 200
    wx_state = start_wx.json()["state"]
    done_wx = client.post(
        "/api/auth/oauth/wechat/sandbox-complete",
        json={"state": wx_state, "display_name": "WeChat Tester", "provider_user_id": "wx-openid-999"},
    )
    assert done_wx.status_code == 200
    wx_token = done_wx.json()["token"]
    assert done_wx.json()["user"]["connected_providers"][0]["provider"] == "wechat"

    # Verify WeChat session works via Bearer token
    wx_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {wx_token}"})
    assert wx_me.status_code == 200
    assert wx_me.json()["user"]["authenticated"] is True
    assert wx_me.json()["user"]["name"] == "WeChat Tester"


def test_saved_answers_retention_expiry_and_fifo_quota(client: TestClient):
    from backend.app.db import get_conn
    from backend.app.services.answer_store import save_user_answers

    headers = {"X-Session-Id": "ans-retention-test-01"}

    # 1. Default retention settings (30d / 100 MB) and update to 180d (6 months)
    s0 = client.get("/api/answers/settings", headers=headers).json()
    assert s0["answer_retention_days"] == 30
    assert s0["storage_limit_mb"] == 100

    s1 = client.patch(
        "/api/answers/settings",
        headers=headers,
        json={"answer_retention_days": 180},
    )
    assert s1.status_code == 200
    assert s1.json()["answer_retention_days"] == 180

    # 2. Save & restore mock answers (kept for back-check until expired)
    put_res = client.put(
        "/api/answers",
        headers=headers,
        json={
            "scope": "mock",
            "exam_id": "cet6-mock-demo-001",
            "subsection": "",
            "answers": {"mcqAnswers": {"1": "A", "2": "C"}, "essay": "My saved draft essay."},
        },
    )
    assert put_res.status_code == 200

    get_res = client.get(
        "/api/answers?scope=mock&exam_id=cet6-mock-demo-001",
        headers=headers,
    ).json()
    assert get_res["saved"]["answers"]["mcqAnswers"]["1"] == "A"
    assert get_res["saved"]["answers"]["essay"] == "My saved draft essay."

    # 3. FIFO oldest-first eviction when per-user storage exceeds limit
    conn = get_conn()
    try:
        # Insert an older record and a newer record, then enforce a small byte limit
        save_user_answers(
            conn,
            "ans-retention-test-01",
            scope="writing",
            exam_id="old-exam",
            answers={"text": "X" * 2000},
        )
        conn.execute(
            "UPDATE saved_answers SET updated_at = '2020-01-01T00:00:00+00:00' WHERE exam_id = 'old-exam'"
        )
        conn.commit()

        quota_res = save_user_answers(
            conn,
            "ans-retention-test-01",
            scope="writing",
            exam_id="new-exam",
            answers={"text": "Y" * 1000},
            limit_bytes_override=1500,
        )
        assert quota_res["evicted_count"] >= 1
        old_row = conn.execute(
            "SELECT id FROM saved_answers WHERE user_id = ? AND exam_id = 'old-exam'",
            ("ans-retention-test-01",),
        ).fetchone()
        new_row = conn.execute(
            "SELECT id FROM saved_answers WHERE user_id = ? AND exam_id = 'new-exam'",
            ("ans-retention-test-01",),
        ).fetchone()
        assert old_row is None
        assert new_row is not None
    finally:
        conn.close()


def test_issue_reports_auto_triage_admin_queue_and_notifications(client: TestClient):
    # 1. Guest submits a critical crash bug -> auto-triaged as bug / critical / P0
    r1 = client.post(
        "/api/reports",
        headers={"X-Session-Id": "bug-reporter-01"},
        json={
            "title": "500 crash when submitting mock exam",
            "description": "Got a blank page and 500 error during full mock submit.",
            "active_tab": "mock",
            "device_class": "pc",
        },
    )
    assert r1.status_code == 200
    rep1 = r1.json()["report"]
    assert rep1["report_type"] == "bug"
    assert rep1["impact"] == "critical"
    assert rep1["priority"] == "P0"

    # 2. Guest submits an enhancement request -> auto-triaged as er / low / P3
    r2 = client.post(
        "/api/reports",
        headers={"X-Session-Id": "bug-reporter-01"},
        json={
            "title": "Feature request: add dark mode theme",
            "description": "Would be nice to support dark mode for late night study.",
            "active_tab": "dashboard",
            "device_class": "mobile",
        },
    )
    assert r2.status_code == 200
    rep2 = r2.json()["report"]
    assert rep2["report_type"] == "er"
    assert rep2["priority"] == "P3"

    # 3. Guest cannot access Admin reports or notification settings
    assert client.get("/api/admin/reports", headers={"X-Session-Id": "bug-reporter-01"}).status_code == 401
    assert (
        client.get("/api/admin/notifications/settings", headers={"X-Session-Id": "bug-reporter-01"}).status_code
        == 401
    )

    # 4. Register first account (admin) -> can list/filter reports, configure Slack/WeChat/Email/Mobile, and mark pr_ready
    reg = client.post(
        "/api/auth/register",
        json={"username": "opsadmin", "password": "password123", "display_name": "Ops Admin"},
    )
    assert reg.status_code == 200
    admin_headers = {"Authorization": f"Bearer {reg.json()['token']}"}

    queue = client.get("/api/admin/reports?priority=P0", headers=admin_headers).json()["reports"]
    assert len(queue) == 1
    assert queue[0]["id"] == rep1["id"]

    # Configure notification channels in Admin backend
    ns = client.patch(
        "/api/admin/notifications/settings",
        headers=admin_headers,
        json={
            "slack_enabled": True,
            "slack_webhook_url": "https://hooks.slack.com/services/T000/B000/XXXX",
            "wechat_enabled": True,
            "wechat_webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=demo",
            "email_enabled": True,
            "email_recipients": "admin@example.com",
            "mobile_enabled": True,
            "mobile_webhook_url": "https://api.day.app/demo",
            "notify_on_p0_p1": True,
            "notify_on_pr_ready": True,
        },
    )
    assert ns.status_code == 200
    assert ns.json()["slack_enabled"] is True
    assert ns.json()["wechat_enabled"] is True
    assert ns.json()["email_enabled"] is True
    assert ns.json()["mobile_enabled"] is True

    # Transition report to approved_deploy (manual deploy gate)
    upd = client.patch(
        f"/api/admin/reports/{rep1['id']}",
        headers=admin_headers,
        json={"status": "approved_deploy", "pr_url": "https://github.com/bingy1234163/Exam4CET6WAI/pull/99"},
    )
    assert upd.status_code == 200
    assert upd.json()["report"]["status"] == "approved_deploy"
    assert upd.json()["report"]["deploy_approved_by"] == "Ops Admin"


def test_wechat_and_alipay_payments_and_admin_refund(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"username": "payadmin", "password": "password123", "display_name": "Pay Admin"},
    )
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}

    # 1. Fetch plans & providers (WeChat Pay + Alipay)
    plans_res = client.get("/api/payments/plans", headers=headers)
    assert plans_res.status_code == 200
    data = plans_res.json()
    assert {p["provider"] for p in data["providers"]} == {"wechat", "alipay"}
    assert data["entitlement"]["is_pro"] is False

    # 2. Create WeChat Pay Native QR order & complete via sandbox
    wx_ord = client.post(
        "/api/payments/orders",
        headers=headers,
        json={"provider": "wechat", "plan_id": "pro_season"},
    )
    assert wx_ord.status_code == 200
    order = wx_ord.json()["order"]
    assert order["provider"] == "wechat"
    assert order["qr_code_url"].startswith("weixin://")
    assert order["price_cny"] == 49.0

    paid = client.post(f"/api/payments/orders/{order['id']}/sandbox-pay", headers=headers)
    assert paid.status_code == 200
    assert paid.json()["order"]["status"] == "paid"
    assert paid.json()["entitlement"]["is_pro"] is True
    assert paid.json()["entitlement"]["plan_tier"] == "pro_season"

    # 3. Create Alipay order & complete via webhook
    ali_ord = client.post(
        "/api/payments/orders",
        headers=headers,
        json={"provider": "alipay", "plan_id": "pro_monthly"},
    )
    assert ali_ord.status_code == 200
    ali = ali_ord.json()["order"]
    assert "alipay" in ali["checkout_url"]

    wh = client.post(
        "/api/payments/webhook/alipay",
        json={
            "out_trade_no": ali["out_trade_no"],
            "provider_trade_no": "ALI-2026-DEMO",
            "trade_status": "TRADE_SUCCESS",
        },
    )
    assert wh.status_code == 200
    assert wh.json()["order"]["status"] == "paid"

    # 4. Admin lists revenue and refunds Alipay order
    adm = client.get("/api/admin/payments/orders", headers=headers).json()
    assert adm["summary"]["paid_orders"] == 2
    assert adm["summary"]["total_revenue_cny"] == 68.0

    ref = client.post(f"/api/admin/payments/orders/{ali['id']}/refund", headers=headers)
    assert ref.status_code == 200
    assert ref.json()["order"]["status"] == "refunded"


def test_free_15min_daily_ai_coach_quota_and_pro_unlock(client: TestClient):
    from backend.app.db import get_conn
    from backend.app.services.payments import _today_utc

    headers = {"X-Session-Id": "free-quota-user-01"}

    # 1. Free user starts with 15 min (900s) daily AI Coach quota
    q0 = client.get("/api/chat/quota", headers=headers).json()
    assert q0["is_pro"] is False
    assert q0["limit_seconds"] == 900
    assert q0["remaining_seconds"] == 900
    assert q0["exceeded"] is False

    # 2. Exhaust today's 900s -> POST /api/chat/message returns HTTP 402
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO chat_daily_usage (user_id, usage_date, used_seconds, last_active_at)
            VALUES (?, ?, 900, '2026-01-01T00:00:00+00:00')
            ON CONFLICT(user_id, usage_date) DO UPDATE SET used_seconds = 900
            """,
            ("free-quota-user-01", _today_utc()),
        )
        conn.commit()
    finally:
        conn.close()

    blocked = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "Help me with Listening", "context": {"active_tab": "listening"}},
    )
    assert blocked.status_code == 402

    # 3. Upgrade to Pro via WeChat Pay sandbox -> unlimited AI Coach unlocked
    ord_res = client.post(
        "/api/payments/orders",
        headers=headers,
        json={"provider": "wechat", "plan_id": "pro_monthly"},
    ).json()["order"]
    client.post(f"/api/payments/orders/{ord_res['id']}/sandbox-pay", headers=headers)

    q1 = client.get("/api/chat/quota", headers=headers).json()
    assert q1["is_pro"] is True
    assert q1["unlimited"] is True
    assert q1["exceeded"] is False

    ok_chat = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "Help me with Listening", "context": {"active_tab": "listening"}},
    )
    assert ok_chat.status_code == 200


def test_admin_console_config_rbac_and_data_analysis_tool(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"username": "consoleadmin", "password": "password123", "display_name": "Console Admin"},
    )
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}

    # 1. Update App Config (Free AI Coach limit -> 20 min) & verify quota honors it
    upd_cfg = client.patch(
        "/api/admin/config",
        headers=headers,
        json={"free_ai_coach_daily_minutes": 20, "app_banner_notice": "Mock Sprint Live"},
    )
    assert upd_cfg.status_code == 200
    assert upd_cfg.json()["config"]["free_ai_coach_daily_minutes"] == 20
    q = client.get("/api/chat/quota", headers={"X-Session-Id": "cfg-free-user"}).json()
    assert q["limit_seconds"] == 1200

    # 2. Edit RBAC Permissions for teacher role
    rb = client.put(
        "/api/admin/rbac/permissions/teacher",
        headers=headers,
        json={"permissions": ["practice:read", "content:manage", "analytics:read"]},
    )
    assert rb.status_code == 200
    assert "analytics:read" in rb.json()["roles"]["teacher"]

    # 3. Admin Analytics overview & read-only SQL Data Explorer
    an = client.get("/api/admin/analytics", headers=headers)
    assert an.status_code == 200
    assert an.json()["kpis"]["total_users"] >= 1
    assert len(an.json()["preset_queries"]) >= 4

    ok_sql = client.post(
        "/api/admin/analytics/query",
        headers=headers,
        json={"sql": "SELECT role, COUNT(*) AS cnt FROM users GROUP BY role"},
    )
    assert ok_sql.status_code == 200
    assert ok_sql.json()["columns"] == ["role", "cnt"]
    assert ok_sql.json()["row_count"] >= 1

    # 4. Write / DDL SQL must be blocked
    bad_sql = client.post(
        "/api/admin/analytics/query",
        headers=headers,
        json={"sql": "DELETE FROM users"},
    )
    assert bad_sql.status_code == 400


def test_issue_report_with_contact_email_and_screenshot(client: TestClient):
    headers = {"X-Session-Id": "reporter-ss-01"}
    tiny_png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    res = client.post(
        "/api/reports",
        headers=headers,
        json={
            "title": "Button freeze on Reading B",
            "description": "Clicking match button froze the view",
            "active_tab": "reading",
            "contact_email": "student@university.edu.cn",
            "contact_info": "WeChat: cet6_tester",
            "screenshot_data_url": tiny_png,
            "context": {"last_error": "TypeError: Cannot read properties of undefined"},
        },
    )
    assert res.status_code == 200
    rep = res.json()["report"]
    assert rep["contact_email"] == "student@university.edu.cn"
    assert rep["contact_info"] == "WeChat: cet6_tester"
    assert rep["screenshot_data_url"] == tiny_png
    assert rep["priority"] in ("P0", "P1")

    mine = client.get("/api/reports/mine", headers=headers).json()["reports"]
    assert len(mine) == 1
    assert mine[0]["id"] == rep["id"]
    assert mine[0]["screenshot_data_url"] == tiny_png


def test_wordrememberwai_fsrs_flashcards(client: TestClient):
    headers = {"X-Session-Id": "flashcard-fsrs-01"}

    # 1. Seed built-in CET-6 Core wordbook (18 words)
    seeded = client.post("/api/flashcards/seed-cet6", headers=headers)
    assert seeded.status_code == 200
    assert seeded.json()["added"] == 18

    # 2. List due cards with FSRS interval previews
    due_res = client.get("/api/flashcards/cards?deck_id=cet6_core&filter_mode=due", headers=headers)
    assert due_res.status_code == 200
    cards = due_res.json()["cards"]
    assert len(cards) == 18
    first = cards[0]
    assert set(first["interval_previews"].keys()) == {"again", "hard", "good", "easy"}

    # 3. Review card with 'good' -> advances to review state with positive stability
    rev = client.post(f"/api/flashcards/cards/{first['id']}/review", headers=headers, json={"rating": "good"})
    assert rev.status_code == 200
    updated = rev.json()["card"]
    assert updated["state"] == "review"
    assert updated["stability"] >= 3.0
    assert updated["reviews_count"] == 1

    # 4. Trigger leech detection after 4 'again' lapses on second card
    second = cards[1]
    for _ in range(4):
        r = client.post(f"/api/flashcards/cards/{second['id']}/review", headers=headers, json={"rating": "again"})
        assert r.status_code == 200
    assert r.json()["card"]["is_leech"] is True

    # 5. CSV import into custom deck + stats/14-day forecast
    imp = client.post(
        "/api/flashcards/import-csv",
        headers=headers,
        json={"csv_text": "word,meaning,source_sentence\ncoherent,连贯的,A coherent essay wins higher scores.", "deck_id": "custom"},
    )
    assert imp.status_code == 200
    assert imp.json()["imported"] == 1

    stats = client.get("/api/flashcards/stats", headers=headers)
    assert stats.status_code == 200
    s = stats.json()
    assert s["total"] >= 19
    assert s["leeches_count"] >= 1
    assert len(s["forecast_14d"]) == 14

    # 6. Fun Play interest-area word pack (curated preset + custom topic)
    pack = client.post("/api/flashcards/fun-pack", headers=headers, json={"topic": "AI & Tech", "count": 8})
    assert pack.status_code == 200
    p = pack.json()
    assert len(p["words"]) == 8
    assert "{" in p["story"] and "}" in p["story"]
    custom_pack = client.post("/api/flashcards/fun-pack", headers=headers, json={"topic": "Coffee Roasting", "count": 6})
    assert custom_pack.status_code == 200
    assert len(custom_pack.json()["words"]) >= 5


def test_admin_exam_generation_studio_and_ai_chat(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"username": "examstudioadmin", "password": "password123", "display_name": "Exam Admin"},
    )
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}

    # 1. List existing exams with 5-dimension quality summary
    cat = client.get("/api/admin/exams", headers=headers)
    assert cat.status_code == 200
    data = cat.json()
    assert data["summary"]["total_exams"] >= 1
    assert len(data["exams"]) >= 1

    # 2. Generate a new calibrated CET-6 exam and persist to SQLite
    gen = client.post(
        "/api/admin/exams/generate",
        headers=headers,
        json={"topic": "Quantum Computing & Higher Education", "mode": "offline", "title": "CET-6 Studio Mock"},
    )
    assert gen.status_code == 200
    g = gen.json()
    assert g["used_mode"] == "offline"
    assert g["exam"]["title"] == "CET-6 Studio Mock"
    assert g["exam"]["quality_score"] >= 80.0
    new_id = g["exam"]["id"]

    # 3. Inspect full 5-dimension quality breakdown
    det = client.get(f"/api/admin/exams/{new_id}", headers=headers)
    assert det.status_code == 200
    d = det.json()
    assert d["id"] == new_id
    assert "structural_compliance" in d["assessment"]["dimensions"]
    assert "writing_topic" in d["section_summary"]

    # 4. Discuss exam status, explain metrics & get improvement suggestions via AI Chat
    chat = client.post(
        "/api/admin/exams/chat",
        headers=headers,
        json={"message": "Explain the status of this exam and how to improve it.", "exam_id": new_id},
    )
    assert chat.status_code == 200
    c = chat.json()
    assert len(c["reply"]) > 20
    assert isinstance(c["suggested_actions"], list) and len(c["suggested_actions"]) >= 1

    # 5. Delete generated exam (catalog still retains original seeded exams)
    dl = client.delete(f"/api/admin/exams/{new_id}", headers=headers)
    assert dl.status_code == 200
    assert dl.json()["deleted"] is True


def test_error_replay_flow_hint_1week_and_resolve(client: TestClient):
    headers = {"X-Session-Id": "error-replay-tester-01"}

    # 1. Fetch default error replay (reverse chronological, last 30 days)
    res = client.get("/api/error-replay?section=all&order=desc&range_days=30", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["order"] == "desc"
    assert data["range_days"] == 30
    assert len(data["items"]) >= 1

    item = data["items"][0]
    assert item["original_stem"]
    assert isinstance(item["options"], dict)
    assert item["hint"]["analysis"]
    assert item["hint"]["skill_hint"]
    assert item["takeaway"]
    assert isinstance(item["related_areas"], list) and len(item["related_areas"]) >= 1

    # 2. Verify ascending time-order toggle works
    res_asc = client.get("/api/error-replay?section=all&order=asc&range_days=30", headers=headers)
    assert res_asc.status_code == 200
    assert res_asc.json()["order"] == "asc"

    # 3. Confirm correct answer -> schedules 1-week recheck (hidden from active due list by default)
    correct_ans = item["correct_answer"]
    sub = client.post(
        f"/api/mistakes/{item['id']}/redrill",
        headers=headers,
        json={"selected_answer": correct_ans},
    )
    assert sub.status_code == 200
    sdata = sub.json()
    assert sdata["is_correct"] is True
    assert sdata["next_review_at"] != ""
    assert sdata["resolved"] is False
    assert sdata["can_resolve"] is True
    assert sdata["takeaway"]
    assert len(sdata["related_areas"]) >= 1

    # Should no longer appear in active due list, but should appear when include_scheduled=true
    after_due = client.get("/api/error-replay?section=all&range_days=30", headers=headers).json()
    assert all(x["id"] != item["id"] for x in after_due["items"])
    assert after_due["counts"]["scheduled"] >= 1

    after_sched = client.get(
        "/api/error-replay?section=all&range_days=30&include_scheduled=true",
        headers=headers,
    ).json()
    sched_match = [x for x in after_sched["items"] if x["id"] == item["id"]]
    assert len(sched_match) == 1
    assert sched_match[0]["replay_status"] == "scheduled"
    assert sched_match[0]["days_until_review"] >= 6

    # 4. Mark Resolved -> moves to resolved state
    rsv = client.post(
        f"/api/mistakes/{item['id']}/resolve",
        headers=headers,
        json={"resolved": True},
    )
    assert rsv.status_code == 200
    assert rsv.json()["resolved"] is True

    after_rsv = client.get(
        "/api/error-replay?section=all&range_days=30&include_resolved=true",
        headers=headers,
    ).json()
    rsv_match = [x for x in after_rsv["items"] if x["id"] == item["id"]]
    assert len(rsv_match) == 1
    assert rsv_match[0]["resolved"] is True


def test_auto_log_monitor_creates_deduplicated_issue_with_stack_trace(client: TestClient):
    from backend.app.services.log_viewer import record_exception

    reg = client.post(
        "/api/auth/register",
        json={"username": "logmonadmin", "password": "password123", "display_name": "Log Admin"},
    )
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}

    # Trigger an exception twice on the same endpoint -> should create 1 deduplicated issue with stack trace
    try:
        raise RuntimeError("synthetic db timeout in monitor test")
    except RuntimeError as exc:
        first = record_exception(method="GET", path="/api/synthetic/boom", exc=exc, duration_ms=42.5)
        second = record_exception(method="GET", path="/api/synthetic/boom", exc=exc, duration_ms=45.0)

    assert first["issue_id"].startswith("iss-")
    assert second["issue_id"] == first["issue_id"]

    # Search logs via /api/admin/logs
    logs_res = client.get("/api/admin/logs?q=synthetic&level=ERROR&status_min=500", headers=headers)
    assert logs_res.status_code == 200
    data = logs_res.json()
    assert data["summary"]["auto_monitor_enabled"] is True
    assert any(e["issue_id"] == first["issue_id"] and "Traceback" in e["traceback"] for e in data["entries"])

    # Verify the created issue in /api/admin/reports contains the error & stack trace
    rep_res = client.get("/api/admin/reports", headers=headers)
    assert rep_res.status_code == 200
    reports = rep_res.json()["reports"]
    matched = [r for r in reports if r["id"] == first["issue_id"]]
    assert len(matched) == 1
    assert "synthetic db timeout" in matched[0]["description"]
    assert "Stack Trace" in matched[0]["description"]
    assert matched[0]["context"]["occurrences"] >= 2

    # Verify default auto-log notification channels: Slack & Email ON by default, Mobile & WeChat optional (OFF)
    ns = client.get("/api/admin/notifications/settings", headers=headers)
    assert ns.status_code == 200
    ns_json = ns.json()
    assert ns_json["notify_on_auto_log"] is True
    assert ns_json["auto_log_slack"] is True
    assert ns_json["auto_log_email"] is True
    assert ns_json["auto_log_mobile"] is False
    assert ns_json["auto_log_wechat"] is False
    assert ns_json["notify_on_manual_report"] is True
    assert ns_json["manual_report_slack"] is True
    assert ns_json["manual_report_email"] is True
    assert ns_json["manual_report_mobile"] is False
    assert ns_json["manual_report_wechat"] is False

    upd = client.patch(
        "/api/admin/notifications/settings",
        headers=headers,
        json={
            "auto_log_mobile": True,
            "auto_log_wechat": True,
            "manual_report_mobile": True,
            "manual_report_wechat": True,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["auto_log_mobile"] is True
    assert upd.json()["auto_log_wechat"] is True
    assert upd.json()["manual_report_mobile"] is True
    assert upd.json()["manual_report_wechat"] is True

    # Manual issue report also dispatches notification using configured manual_report_* channels
    manual_rep = client.post(
        "/api/reports",
        headers=headers,
        json={
            "title": "Minor typo in reading hint",
            "description": "Small spacing issue on Reading B hint",
            "report_type": "bug",
            "active_tab": "reading",
            "contact_email": "student@example.com",
        },
    )
    assert manual_rep.status_code == 200
    assert "alerts_dispatched" in manual_rep.json()["report"]


def test_user_custom_exam_generation_with_oob_exams(client: TestClient) -> None:
    headers = {"X-User-Id": "custom-exam-student"}
    before = client.get("/api/exams", headers=headers)
    assert before.status_code == 200
    before_exams = before.json()["exams"]
    assert any(e.get("category") == "oob" for e in before_exams)

    gen = client.post(
        "/api/exams/generate-custom",
        headers=headers,
        json={
            "prompt": "AI ethics and renewable energy in modern universities",
            "title": "My Custom AI & Green Tech CET-6",
            "focus_section": "reading",
            "difficulty": "challenging",
            "mode": "offline",
        },
    )
    assert gen.status_code == 200
    body = gen.json()
    assert body["exam"]["category"] == "custom"
    assert body["exam"]["source"].startswith("user_custom_")
    assert body["exam"]["title"] == "My Custom AI & Green Tech CET-6"

    after = client.get("/api/exams", headers=headers)
    assert after.status_code == 200
    after_exams = after.json()["exams"]
    assert any(e["id"] == body["exam"]["id"] and e["category"] == "custom" for e in after_exams)
    assert any(e["category"] == "oob" for e in after_exams)


def test_scoring_self_score_and_action_breakdown(client: TestClient) -> None:
    headers = {"X-User-Id": "scoring-student"}
    ov0 = client.get("/api/scoring/overview", headers=headers)
    assert ov0.status_code == 200
    d0 = ov0.json()
    assert "summary" in d0 and "by_action" in d0 and "by_section" in d0 and "by_period" in d0

    saved = client.post(
        "/api/scoring/self-score",
        headers=headers,
        json={
            "label": "Saturday Self-Check",
            "listening_a": 6,
            "listening_b": 5,
            "listening_c": 7,
            "reading_a": 7,
            "reading_b": 8,
            "reading_c": 8,
            "writing_raw": 11,
            "translation_raw": 11,
            "note": "Steady pace",
        },
    )
    assert saved.status_code == 200
    ss = saved.json()["self_score"]
    assert ss["total_score_710"] > 425
    ov1 = saved.json()["overview"]
    assert ov1["summary"]["latest_self_score"] == ss["total_score_710"]
    assert ov1["summary"]["total_points"] >= 20

    deleted = client.delete(f"/api/scoring/self-score/{ss['id']}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_multiplayer_arena_all_four_modes(client: TestClient) -> None:
    p1 = {"X-Session-Id": "mp-player-1"}
    p2 = {"X-Session-Id": "mp-player-2"}

    # 1. Word Battle Room (create, join, start, answer)
    rm = client.post(
        "/api/multiplayer/rooms",
        headers=p1,
        json={"mode": "word_battle", "topic": "AI & Tech", "display_name": "Alice", "include_bot": True},
    )
    assert rm.status_code == 200
    room = rm.json()
    code = room["code"]
    assert len(room["players"]) == 2
    assert room["total_questions"] >= 6

    joined = client.post(f"/api/multiplayer/rooms/{code}/join", headers=p2, json={"display_name": "Bob"})
    assert joined.status_code == 200
    assert len(joined.json()["players"]) == 3

    started = client.post(f"/api/multiplayer/rooms/{code}/start", headers=p1)
    assert started.status_code == 200
    assert started.json()["status"] == "active"

    ans = client.post(
        f"/api/multiplayer/rooms/{code}/answer",
        headers=p1,
        json={"question_index": 0, "choice": "A", "elapsed_ms": 3200},
    )
    assert ans.status_code == 200
    assert "correct_answer" in ans.json()

    # 2. Reading / Listening MCQ Speed Duel Room
    duel = client.post(
        "/api/multiplayer/rooms",
        headers=p1,
        json={"mode": "mcq_duel", "topic": "Reading C Speed Duel", "display_name": "Alice", "include_bot": False},
    )
    assert duel.status_code == 200
    assert duel.json()["mode"] == "mcq_duel"
    assert duel.json()["total_questions"] == 5

    # 3. Async "Beat My Score" Challenge Link
    ch = client.post(
        "/api/multiplayer/challenges",
        headers=p1,
        json={"mode": "word_battle", "topic": "Finance & Business", "display_name": "Alice"},
    )
    assert ch.status_code == 200
    ch_code = ch.json()["code"]
    sub = client.post(
        f"/api/multiplayer/challenges/{ch_code}/submit",
        headers=p2,
        json={"display_name": "Bob", "answers": {"0": "A", "1": "B"}, "duration_sec": 25},
    )
    assert sub.status_code == 200
    assert len(sub.json()["challenge"]["attempts"]) == 1

    # 4. Study Squads & Weekly Leaderboard
    sq = client.post(
        "/api/multiplayer/squads",
        headers=p1,
        json={"name": "CET6 Crushers", "display_name": "Alice", "weekly_goal_points": 1500},
    )
    assert sq.status_code == 200
    sq_code = sq.json()["squads"][0]["code"]
    sq_join = client.post(
        f"/api/multiplayer/squads/{sq_code}/join",
        headers=p2,
        json={"display_name": "Bob"},
    )
    assert sq_join.status_code == 200
    assert len(sq_join.json()["squads"][0]["members"]) == 2
    assert len(sq_join.json()["leaderboard"]) >= 1


def test_wai_society_ecosystem_wallet_marketplace_chat_and_plaza(client: TestClient) -> None:
    seller = {"X-Session-Id": "soc-seller-1"}
    buyer = {"X-Session-Id": "soc-buyer-2"}

    # Seeded wallet & listings
    w0 = client.get("/api/society/wallet", headers=buyer)
    assert w0.status_code == 200
    assert w0.json()["balance_coins"] >= 200

    ls0 = client.get("/api/society/listings", headers=buyer)
    assert ls0.status_code == 200
    assert len(ls0.json()["listings"]) >= 5

    # Create a WAI Coins listing & buy it
    created = client.post(
        "/api/society/listings",
        headers=seller,
        json={
            "seller_name": "SellerA",
            "category": "utility",
            "trade_mode": "coins",
            "title": "CET-6 Listening C Cue Sheet",
            "description": "Top 40 lecture transition phrases",
            "price_coins": 40,
            "payload_note": "UNLOCK-CUE-40",
        },
    )
    assert created.status_code == 200
    item_id = created.json()["listing"]["id"]

    bought = client.post(
        f"/api/society/listings/{item_id}/acquire",
        headers=buyer,
        json={"buyer_name": "BuyerB"},
    )
    assert bought.status_code == 200
    assert bought.json()["wallet"]["balance_coins"] == w0.json()["balance_coins"] - 40
    assert any(i["listing_id"] == item_id for i in bought.json()["wallet"]["inventory"])

    # Live multi-channel chat
    ch_post = client.post(
        "/api/society/chat",
        headers=buyer,
        json={"channel": "trade-floor", "display_name": "BuyerB", "content": "Anyone trading Reading decks?"},
    )
    assert ch_post.status_code == 200
    assert any("Reading decks" in m["content"] for m in ch_post.json()["messages"])

    # Plaza feed post & like
    p_res = client.post(
        "/api/society/posts",
        headers=seller,
        json={"display_name": "SellerA", "tag": "utility", "title": "My CET-6 Toolkit", "body": "Sharing my best study notes!"},
    )
    assert p_res.status_code == 200
    post_id = p_res.json()["posts"][0]["id"]
    liked = client.post(f"/api/society/posts/{post_id}/like", headers=buyer)
    assert liked.status_code == 200
    assert liked.json()["posts"][0]["likes"] >= 1


def test_flashcards_no_repeated_words_across_decks_and_guest_merge(client: TestClient) -> None:
    guest = {"X-Session-Id": "guest-dedup-1"}
    # Trigger guest demo seeding + add a word in context deck, then try adding same word in custom deck
    r0 = client.get("/api/flashcards/cards", headers=guest)
    assert r0.status_code == 200
    c1 = client.post(
        "/api/flashcards/cards",
        headers=guest,
        json={"word": "Resilient", "meaning": "有韧性的", "deck_id": "context"},
    )
    assert c1.status_code == 200
    c2 = client.post(
        "/api/flashcards/cards",
        headers=guest,
        json={"word": " resilient ", "meaning": "能迅速恢复的", "phonetic": "/rɪˈzɪliənt/", "deck_id": "custom"},
    )
    assert c2.status_code == 200
    assert c2.json()["card"]["id"] == c1.json()["card"]["id"]
    assert c2.json()["card"]["phonetic"] == "/rɪˈzɪliənt/"

    # Seed CET-6 core wordbook (which also contains 'resilient') -> must not duplicate 'resilient'
    seeded = client.post("/api/flashcards/seed-cet6", headers=guest)
    assert seeded.status_code == 200
    all_cards = client.get("/api/flashcards/cards?deck_id=all&filter_mode=all", headers=guest).json()["cards"]
    words_lower = [c["word"].strip().lower() for c in all_cards]
    assert len(words_lower) == len(set(words_lower))

    # Register an account from the guest session -> demo-seeded words must not duplicate
    reg = client.post(
        "/api/auth/register",
        headers=guest,
        json={"username": "dedup_fc_student", "password": "Password123!", "display_name": "Dedup Student"},
    )
    assert reg.status_code == 200
    token = reg.json()["token"]
    auth_h = {"Authorization": f"Bearer {token}"}
    acct_cards = client.get("/api/flashcards/cards?deck_id=all&filter_mode=all", headers=auth_h).json()["cards"]
    acct_words = [c["word"].strip().lower() for c in acct_cards]
    assert len(acct_words) == len(set(acct_words))


def test_wordbook_library_and_universal_file_import(client: TestClient) -> None:
    import base64
    import io
    import json
    import os
    import sqlite3
    import tempfile
    import zipfile

    headers = {"X-Session-Id": "wb-import-user"}

    # 1. Wordbook catalog has 5 books including full 570 AWL
    cat = client.get("/api/flashcards/wordbooks", headers=headers)
    assert cat.status_code == 200
    books = {b["id"]: b for b in cat.json()["wordbooks"]}
    assert len(books) == 5
    assert books["awl_academic"]["total_words"] == 570

    # Batch load 50 from AWL
    ld = client.post("/api/flashcards/wordbooks/awl_academic/load", headers=headers, json={"batch_size": 50})
    assert ld.status_code == 200
    assert ld.json()["added"] == 50
    assert ld.json()["remaining"] == 520

    # 2. Import Anki .apkg package (ZIP containing collection.anki2 SQLite)
    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tf:
        db_path = tf.name
    try:
        ac = sqlite3.connect(db_path)
        ac.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, flds TEXT)")
        ac.execute("INSERT INTO notes (id, flds) VALUES (1, ?)", ("<b>serendipity</b>\x1f意外发现珍奇事物的运气\x1fMeeting my study partner was pure serendipity.",))
        ac.commit()
        ac.close()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.write(db_path, arcname="collection.anki2")
        apkg_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    finally:
        os.unlink(db_path)

    r_apkg = client.post(
        "/api/flashcards/import-file",
        headers=headers,
        json={"filename": "my_deck.apkg", "content_base64": apkg_b64, "deck_id": "custom"},
    )
    assert r_apkg.status_code == 200
    assert r_apkg.json()["format"] == "anki_apkg"
    assert r_apkg.json()["imported"] == 1

    # 3. Import Chinese Windows GBK/ANSI CSV
    gbk_bytes = "word,meaning,source_sentence\nebullient,热情洋溢的,She was ebullient after passing CET-6.\n".encode("gbk")
    r_gbk = client.post(
        "/api/flashcards/import-file",
        headers=headers,
        json={"filename": "gbk_list.csv", "content_base64": base64.b64encode(gbk_bytes).decode("ascii")},
    )
    assert r_gbk.status_code == 200
    assert r_gbk.json()["imported"] == 1
    assert r_gbk.json()["encoding"] in ("gb18030", "gbk")

    # 4. Import JSON + Anki TSV (with duplicate word skipped)
    tsv_bytes = "#separator:tab\nebullient\t热情洋溢的\nquixotic\t不切实际的\tA quixotic plan.\n".encode("utf-8")
    r_tsv = client.post(
        "/api/flashcards/import-file",
        headers=headers,
        json={"filename": "anki_export.txt", "content_base64": base64.b64encode(tsv_bytes).decode("ascii")},
    )
    assert r_tsv.status_code == 200
    assert r_tsv.json()["imported"] == 1
    assert r_tsv.json()["skipped_duplicates"] == 1

    json_bytes = json.dumps([{"word": "perspicacious", "meaning": "有洞察力的"}]).encode("utf-8")
    r_json = client.post(
        "/api/flashcards/import-file",
        headers=headers,
        json={"filename": "words.json", "content_base64": base64.b64encode(json_bytes).decode("ascii")},
    )
    assert r_json.status_code == 200
    assert r_json.json()["format"] == "json"
    assert r_json.json()["imported"] == 1


def test_global_default_wordbook_and_function_wordbook_scopes(client: TestClient) -> None:
    headers = {"X-User-Id": "wordbook-scope-student"}

    # 1. Profile defaults to cet6_core + show_chinese=True and persists global updates
    p0 = client.get("/api/profile", headers=headers)
    assert p0.status_code == 200
    assert p0.json()["default_wordbook"] == "cet6_core"
    assert p0.json()["show_chinese"] is True

    p1 = client.put(
        "/api/profile",
        headers=headers,
        json={"default_wordbook": "awl_academic", "show_chinese": False},
    )
    assert p1.status_code == 200
    assert p1.json()["default_wordbook"] == "awl_academic"
    assert p1.json()["show_chinese"] is False

    # 2. Wordbook words endpoint serves words directly for any book
    wb_words = client.get("/api/flashcards/wordbooks/awl_academic/words?limit=15", headers=headers)
    assert wb_words.status_code == 200
    wb_body = wb_words.json()
    assert wb_body["book_id"] == "awl_academic"
    assert wb_body["total_words"] == 570
    assert len(wb_body["words"]) == 15

    # 3. Custom exam generation accepts local wordbook_id override
    ex_res = client.post(
        "/api/exams/generate-custom",
        headers=headers,
        json={
            "prompt": "Academic research ethics and innovation",
            "mode": "offline",
            "wordbook_id": "oxford_b2_c1",
        },
    )
    assert ex_res.status_code == 200
    assert ex_res.json()["user_request"]["wordbook_id"] == "oxford_b2_c1"

    # 4. Multiplayer Word Battle room accepts local wordbook_id override
    room_res = client.post(
        "/api/multiplayer/rooms",
        headers=headers,
        json={
            "mode": "word_battle",
            "topic": "AI & Tech",
            "display_name": "ScopeHost",
            "wordbook_id": "toefl_ielts",
        },
    )
    assert room_res.status_code == 200
    room_body = room_res.json()
    assert "TOEFL" in room_body["topic"]
    assert room_body["total_questions"] == 8

















