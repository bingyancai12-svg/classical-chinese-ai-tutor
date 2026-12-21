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

    # Cannot jump to Act 2 in quest mode before completing Act 1 quest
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

    # Completing Act 1 quest unlocks Act 2 immediately in quest mode
    adv = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 2},
    )
    assert adv.status_code == 200
    assert adv.json()["current_act"] == 2

    # 防抄捷徑：首次答錯只回「待訂正」，不亮正解
    q1_wrong1 = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "HMY-Q-1-2",
            "selected_option_ids": ["A"],
        },
    ).json()
    assert q1_wrong1["is_correct"] is False
    assert q1_wrong1["attempts"] == 1
    assert q1_wrong1["answer_revealed"] is False
    assert q1_wrong1["correct_option_ids"] is None
    assert q1_wrong1["explanation"] is None

    # 第 2 次答錯才亮正解與解析
    q1_wrong2 = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "HMY-Q-1-2",
            "selected_option_ids": ["C"],
        },
    ).json()
    assert q1_wrong2["is_correct"] is False
    assert q1_wrong2["attempts"] == 2
    assert q1_wrong2["answer_revealed"] is True
    assert q1_wrong2["correct_option_ids"] == ["B"]
    assert q1_wrong2["explanation"]

    tutor = client.post(
        "/api/chat/tutor",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 1,
            "question": "請解釋「王」跟「軍」的詞類活用",
            "quiz_id": "HMY-Q-1-2",
        },
    ).json()
    assert "詞類活用" in tutor["reply"]

    # Pass self-authored quiz
    q1_right = client.post(
        "/api/quiz/submit",
        json={"profile_id": pid, "theme_id": "hongmenyan", "quiz_id": "HMY-Q-1-2", "selected_option_ids": ["B"]},
    ).json()
    assert q1_right["is_correct"] is True
    assert q1_right["attempts"] == 3
    assert q1_right["answer_revealed"] is True

    # Submit a real CEEC final quiz (115 學測國綜 Q4)
    final_q = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "CEEC-115-Q4",
            "selected_option_ids": ["B"],
        },
    ).json()
    assert final_q["is_correct"] is True
    assert final_q["attempts"] == 1
    assert final_q["answer_revealed"] is True

    summary = client.get(f"/api/summary/{pid}/hongmenyan").json()
    assert summary["correct_quizzes"] == 2
    assert summary["first_try_correct_quizzes"] == 2
    assert "dimensions" not in summary
    assert "overall_accuracy" not in summary
    assert len(summary["character_dialogues"]) > 0
    assert all("content" in m and "role" in m and "act_number" in m for m in summary["character_dialogues"])


def test_quiz_attempts_tracked_in_progress(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "計次驗證生"}).json()
    pid = prof["id"]

    first = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "HMY-Q-1-1",
            "selected_option_ids": ["D"],
        },
    ).json()
    assert first["is_correct"] is False
    assert first["attempts"] == 1
    assert first["answer_revealed"] is False

    prog = client.get(f"/api/progress/{pid}/hongmenyan").json()
    assert prog["quiz_attempts"] == {"HMY-Q-1-1": 1}

    second = client.post(
        "/api/quiz/submit",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "quiz_id": "HMY-Q-1-1",
            "selected_option_ids": ["D"],
        },
    ).json()
    assert second["attempts"] == 2
    assert second["answer_revealed"] is True

    prog = client.get(f"/api/progress/{pid}/hongmenyan").json()
    assert prog["quiz_attempts"] == {"HMY-Q-1-1": 2}
    assert prog["quiz_results"]["HMY-Q-1-1"] is False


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


def test_unified_llm_profile_env_presets(monkeypatch, tmp_path) -> None:
    from app.config import get_settings

    monkeypatch.setenv("SKIP_DOTENV", "1")
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "preset.db"))

    monkeypatch.setenv("LLM_PROFILE", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:3b")
    cfg_ol = get_settings()
    assert cfg_ol.llm_profile == "ollama"
    assert cfg_ol.llm_mode == "live"
    assert cfg_ol.active_model == "qwen2.5:3b"
    assert "11434" in cfg_ol.active_base_url
    assert cfg_ol.active_api_key == "ollama"

    monkeypatch.setenv("LLM_PROFILE", "mock")
    cfg_mock = get_settings()
    assert cfg_mock.llm_profile == "mock"
    assert cfg_mock.llm_mode == "mock"

    monkeypatch.setenv("LLM_PROFILE", "uedu")
    monkeypatch.setenv("UEDU_API_KEY", "test-secret-key")
    cfg_uedu = get_settings()
    assert cfg_uedu.llm_profile == "uedu"
    assert cfg_uedu.llm_mode == "live"
    assert cfg_uedu.active_model == "uedu-code"
    assert cfg_uedu.has_uedu_api_key is True


def test_runtime_llm_settings_hot_switch_without_key_leak(client: TestClient) -> None:
    init_cfg = client.get("/api/settings/llm").json()
    assert init_cfg["llm_profile"] == "mock"
    assert init_cfg["llm_mode"] == "mock"
    assert init_cfg["has_uedu_api_key"] is False

    # Reject uedu switch when no API key is configured
    missing_key = client.put("/api/settings/llm", json={"llm_profile": "uedu"})
    assert missing_key.status_code == 400

    # Hot-switch to local Ollama
    ol_res = client.put(
        "/api/settings/llm",
        json={
            "llm_profile": "ollama",
            "ollama_base_url": "http://127.0.0.1:11434/v1",
            "ollama_model": "qwen2.5:3b",
        },
    )
    assert ol_res.status_code == 200
    ol_body = ol_res.json()
    assert ol_body["llm_profile"] == "ollama"
    assert ol_body["llm_mode"] == "live"
    assert ol_body["active_model"] == "qwen2.5:3b"

    # Hot-switch to Uedu with runtime API key and confirm secret is never returned
    uedu_res = client.put(
        "/api/settings/llm",
        json={
            "llm_profile": "uedu",
            "uedu_api_key": "super-secret-runtime-key",
        },
    )
    assert uedu_res.status_code == 200
    assert "super-secret-runtime-key" not in uedu_res.text
    uedu_body = uedu_res.json()
    assert uedu_body["llm_profile"] == "uedu"
    assert uedu_body["has_uedu_api_key"] is True
    assert uedu_body["uedu_key_source"] == "runtime"

    # Switch cleanly back to mock and verify health matches
    mock_res = client.put("/api/settings/llm", json={"llm_profile": "mock"})
    assert mock_res.status_code == 200
    health = client.get("/api/health").json()
    assert health["llm_profile"] == "mock"
    assert health["llm_mode"] == "mock"


def test_run_server_respects_dotenv_when_profile_flag_omitted(monkeypatch, tmp_path) -> None:
    import os
    import sys
    import app.config as config_mod
    import run_server

    fake_env = tmp_path / ".env"
    fake_env.write_text(
        "LLM_PROFILE=uedu\nLLM_MODE=mock\nUEDU_API_KEY=test-dotenv-key\nUEDU_MODEL=uedu-code\n",
        encoding="utf-8",
    )
    keys = ("LLM_PROFILE", "LLM_MODE", "UEDU_API_KEY", "UEDU_MODEL", "OLLAMA_MODEL")
    saved = {k: os.environ.get(k) for k in keys}
    try:
        monkeypatch.setattr(config_mod, "PROJECT_ROOT", tmp_path)
        monkeypatch.setenv("SKIP_DOTENV", "0")
        for k in keys:
            os.environ.pop(k, None)
        monkeypatch.setattr(sys, "argv", ["run_server.py"])
        monkeypatch.setattr(run_server.uvicorn, "run", lambda *args, **kwargs: None)

        run_server.main()
        assert "LLM_PROFILE" not in os.environ
        settings = config_mod.get_settings()
        assert settings.llm_profile == "uedu"
        assert settings.llm_mode == "live"
        assert settings.active_model == "uedu-code"

        # Explicit --profile flag overrides .env as expected
        monkeypatch.setattr(sys, "argv", ["run_server.py", "--profile", "ollama", "--model", "qwen2.5:7b"])
        run_server.main()
        assert os.environ["LLM_PROFILE"] == "ollama"
        assert os.environ["OLLAMA_MODEL"] == "qwen2.5:7b"
    finally:
        for k, val in saved.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val


def test_quest_and_free_mode_act_progress_are_tracked_separately(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "雙模式測試生"}).json()
    pid = prof["id"]

    # Free mode jumps straight to Act 5
    client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "free"})
    adv = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 5},
    )
    assert adv.status_code == 200
    assert adv.json()["current_act"] == 5

    # Switching back to quest: quest progress stays at Act 1 and jumping is still blocked
    client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "quest"})
    prog = client.get(f"/api/progress/{pid}/hongmenyan").json()
    assert prog["current_act"] == 1
    assert prog["highest_unlocked_act"] == 1
    blocked = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 2},
    )
    assert blocked.status_code == 400

    # Switching back to free: Act 5 is preserved
    client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "free"})
    prog = client.get(f"/api/progress/{pid}/hongmenyan").json()
    assert prog["current_act"] == 5


def test_quest_unlock_does_not_leak_into_free_mode(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "反向驗證生"}).json()
    pid = prof["id"]

    # Complete Act 1 quest and unlock Act 2 in quest mode
    client.post(
        "/api/chat/character",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 1,
            "character_id": "xiangyu",
            "message": "項王為何還沒見到劉邦，就下令明天一早要擊破沛公軍？",
        },
    )
    adv = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 2},
    )
    assert adv.status_code == 200

    # Switch to free mode: free track starts at Act 1 and can jump freely
    client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "free"})
    prog = client.get(f"/api/progress/{pid}/hongmenyan").json()
    assert prog["current_act"] == 1
    assert prog["highest_unlocked_act"] == 1
    adv = client.post(
        "/api/acts/advance",
        json={"profile_id": pid, "theme_id": "hongmenyan", "target_act": 5},
    )
    assert adv.status_code == 200

    # Switch back to quest: quest progress is still Act 2
    client.patch(f"/api/profiles/{pid}/mode", json={"study_mode": "quest"})
    prog = client.get(f"/api/progress/{pid}/hongmenyan").json()
    assert prog["current_act"] == 2
    assert prog["highest_unlocked_act"] == 2


def test_legacy_progress_db_migrates_and_persists(test_settings) -> None:
    import sqlite3

    from app.services.storage import StorageService, DEFAULT_PROFILE_ID

    # Simulate an old DB whose progress table lacks the free-mode columns
    conn = sqlite3.connect(test_settings.db_path)
    conn.executescript(
        """
        CREATE TABLE profiles (
            id TEXT PRIMARY KEY,
            nickname TEXT NOT NULL,
            study_mode TEXT NOT NULL DEFAULT 'quest',
            created_at TEXT NOT NULL
        );
        CREATE TABLE progress (
            profile_id TEXT NOT NULL,
            theme_id TEXT NOT NULL,
            current_act INTEGER NOT NULL DEFAULT 1,
            highest_unlocked_act INTEGER NOT NULL DEFAULT 1,
            completed_quest_acts TEXT NOT NULL DEFAULT '[]',
            passed_quiz_acts TEXT NOT NULL DEFAULT '[]',
            off_target_turns TEXT NOT NULL DEFAULT '{}',
            quiz_results TEXT NOT NULL DEFAULT '{}',
            PRIMARY KEY (profile_id, theme_id),
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
        );
        """
    )
    conn.execute(
        "INSERT INTO profiles (id, nickname, study_mode, created_at) VALUES (?, ?, 'quest', ?)",
        (DEFAULT_PROFILE_ID, "舊存檔", "2026-01-01T00:00:00+00:00"),
    )
    conn.execute(
        "INSERT INTO progress (profile_id, theme_id, current_act, highest_unlocked_act) VALUES (?, 'hongmenyan', 3, 3)",
        (DEFAULT_PROFILE_ID,),
    )
    conn.commit()
    conn.close()

    # Opening the old DB migrates it and keeps quest progress intact
    storage = StorageService(test_settings.db_path)
    prog = storage.get_or_init_progress(DEFAULT_PROFILE_ID, "hongmenyan")
    assert prog.current_act == 3
    assert prog.highest_unlocked_act == 3
    assert prog.quiz_attempts == {}

    # "Refresh": re-instantiating on the same DB preserves state; free track starts fresh
    storage2 = StorageService(test_settings.db_path)
    prog2 = storage2.get_or_init_progress(DEFAULT_PROFILE_ID, "hongmenyan")
    assert prog2.current_act == 3
    storage2.update_study_mode(DEFAULT_PROFILE_ID, "free")
    prog3 = storage2.get_or_init_progress(DEFAULT_PROFILE_ID, "hongmenyan")
    assert prog3.current_act == 1


def test_teacher_llm_logs_and_secret_redaction(client: TestClient) -> None:
    prof = client.post("/api/profiles", json={"nickname": "稽核驗證生"}).json()
    pid = prof["id"]
    fake_secret = "sk-test-secret-1234567890abcdef"
    res = client.post(
        "/api/chat/character",
        json={
            "profile_id": pid,
            "theme_id": "hongmenyan",
            "act_number": 1,
            "character_id": "fan_zeng",
            "message": f"曹無傷告密之事如何？測試遮罩 {fake_secret}",
        },
    )
    assert res.status_code == 200

    logs_res = client.get(f"/api/teacher/logs?profile_id={pid}&theme_id=hongmenyan")
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert len(logs) == 1
    entry = logs[0]
    assert entry["channel"] == "character"
    assert entry["character_id"] == "fan_zeng"
    assert isinstance(entry["triggered_rules"], list)
    assert entry["cleaned_reply"] == res.json()["reply"]
    assert fake_secret not in str(entry)



