"""End-to-end REST API tests covering Quest Mode, Free Mode, Quiz grading, Tutor, and Profile switching."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_theme_listing(client: TestClient) -> None:
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["llm_mode"] == "mock"
    assert health["themes_loaded"] >= 1

    themes = client.get("/api/themes").json()
    assert any(t["theme_id"] == "hongmenyan" for t in themes)

    detail = client.get("/api/themes/hongmenyan").json()
    assert len(detail["theme"]["acts"]) == 5
    # Progressive KG check: Act 1 shouldn't show Act 3's sword dance edge
    act1_edges = detail["visible_graphs_by_act"]["1"]["edges"]
    act3_edges = detail["visible_graphs_by_act"]["3"]["edges"]
    assert all(e["appear_act"] <= 1 for e in act1_edges)
    assert any(e["id"] == "rel_fanzeng_yujue" for e in act3_edges)


def test_quest_mode_full_progression_and_summary(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "小張測試"}).json()
    pid = prof["id"]
    assert prof["study_mode"] == "quest"

    # Cannot jump to Act 2 in quest mode before passing Act 1 quiz
    blocked = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 2},
    )
    assert blocked.status_code == 400

    # Complete Act 1 quest via character interview
    chat = client.post(
        "/api/chat/character",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 1,
            "character_id": "xiangyu",
            "message": "項王為何還沒見到劉邦，就下令明天一早要擊破沛公軍？",
        },
    ).json()
    assert chat["quest_completed"] is True
    assert len(chat["cited_segments"]) >= 1

    # Wrong answer first, then ask Tutor, then correct answers
    q1_wrong = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "HMY-Q-1-1",
            "selected_option_ids": ["B"],
        },
    ).json()
    assert q1_wrong["is_correct"] is False

    tutor = client.post(
        "/api/chat/tutor",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 1,
            "question": "請解釋「王」跟「軍」的詞類活用",
            "quiz_id": "HMY-Q-1-1",
        },
    ).json()
    assert "詞類活用" in tutor["reply"]

    # Pass both Act 1 quizzes -> unlocks Act 2
    assert client.post(
        "/api/quiz/submit",
        json={"profile_id": pid, "theme_id": "hongmenyan", "quiz_id": "HMY-Q-1-1", "selected_option_ids": ["A"]},
    ).json()["is_correct"] is True
    assert client.post(
        "/api/quiz/submit",
        json={"profile_id": pid, "theme_id": "hongmenyan", "quiz_id": "HMY-Q-1-2", "selected_option_ids": ["B"]},
    ).json()["is_correct"] is True

    adv = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 2},
    )
    assert adv.status_code == 200
    assert adv.json()["current_act"] == 2

    # Submit a multi-select final quiz
    multi = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "HMY-FINAL-2",
            "selected_option_ids": ["A", "B", "C"],
        },
    ).json()
    assert multi["is_correct"] is True

    summary = client.get(f"/api/summary/{pid}/hongmenyan").json()
    assert summary["correct_quizzes"] == 3
    assert summary["overall_accuracy"] == 100.0


def test_free_mode_and_profile_reset(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "自由探索生"}).json()
    pid = prof["id"]

    mode_res = client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "free"})
    assert mode_res.status_code == 200
    assert mode_res.json()["study_mode"] == "free"

    # Free mode allows jumping directly to Act 5
    adv = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 5},
    )
    assert adv.status_code == 200
    assert adv.json()["current_act"] == 5

    # Chat persists and clears cleanly on reset
    client.post(
        "/api/chat/character",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 5,
            "character_id": "fanzeng",
            "message": "亞父為什麼怒砸玉斗？",
        },
    )
    hist = client.get(f"/api/chat/history/{pid}/hongmenyan?channel=character&character_id=fanzeng").json()
    assert len(hist) == 2

    client.post(f"/api/profiles/{pid}/reset?theme_id=hongmenyan")
    hist_after = client.get(f"/api/chat/history/{pid}/hongmenyan").json()
    assert hist_after == []


def test_backwards_act_navigation_does_not_leak_later_history(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "倒序驗證生"}).json()
    pid = prof["id"]
    client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "free"})

    # Talk to Xiangyu in Act 5
    client.post(
        "/api/chat/character",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 5,
            "character_id": "xiangyu",
            "message": "項王收下白璧置之坐上嗎？",
        },
    )

    # Go back to Act 1 and ask Xiangyu about Act 5 events -> must still block
    act1_res = client.post(
        "/api/chat/character",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 1,
            "character_id": "xiangyu",
            "message": "張良獻上白璧跟玉斗了嗎？",
        },
    ).json()
    assert "白璧" not in act1_res["reply"]
    assert "玉斗" not in act1_res["reply"]


def test_concurrent_progress_init_is_race_safe(test_settings) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from app.services.storage import StorageService, DEFAULT_PROFILE_ID

    storage = StorageService(test_settings.db_path)

    def _call():
        return storage.get_or_init_progress(DEFAULT_PROFILE_ID, "hongmenyan")

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: _call(), range(16)))
    assert len(results) == 16
    assert all(r.current_act == 1 for r in results)


def test_tutor_smart_starters_return_cited_explanations(client: TestClient) -> None:
    for prompt, expected in [
        ("幫我整理本幕最容易考錯的一詞多義", "學測字詞考點"),
        ("為什麼這幕的轉折這麼關鍵？", "核心轉折意義"),
        ("比較這幕登場人物的性格差異", "登場人物性格對照"),
    ]:
        res = client.post(
            "/api/chat/tutor",
            json={
                "profile_id": "guest-default",
                "theme_id": "hongmenyan",
                "act_number": 1,
                "question": prompt,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert expected in body["reply"]
        assert len(body["cited_segments"]) >= 1



