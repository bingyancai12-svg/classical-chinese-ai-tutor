"""SQLite persistence for student profiles, study progress, chat logs, and audit history."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from app.models.api import ProfileOut, ProgressStateOut, StudyMode


DEFAULT_PROFILE_ID = "guest-default"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StorageService:
    """Thread-safe lightweight SQLite store."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    nickname TEXT NOT NULL,
                    study_mode TEXT NOT NULL DEFAULT 'quest',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS progress (
                    profile_id TEXT NOT NULL,
                    theme_id TEXT NOT NULL,
                    current_act INTEGER NOT NULL DEFAULT 1,
                    highest_unlocked_act INTEGER NOT NULL DEFAULT 1,
                    free_current_act INTEGER NOT NULL DEFAULT 1,
                    free_highest_unlocked_act INTEGER NOT NULL DEFAULT 1,
                    completed_quest_acts TEXT NOT NULL DEFAULT '[]',
                    passed_quiz_acts TEXT NOT NULL DEFAULT '[]',
                    off_target_turns TEXT NOT NULL DEFAULT '{}',
                    quiz_results TEXT NOT NULL DEFAULT '{}',
                    quiz_attempts TEXT NOT NULL DEFAULT '{}',
                    PRIMARY KEY (profile_id, theme_id),
                    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL,
                    theme_id TEXT NOT NULL,
                    act_number INTEGER NOT NULL,
                    channel TEXT NOT NULL,
                    character_id TEXT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS llm_audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL,
                    theme_id TEXT NOT NULL,
                    act_number INTEGER NOT NULL,
                    channel TEXT NOT NULL,
                    character_id TEXT,
                    provider_mode TEXT NOT NULL,
                    model TEXT NOT NULL DEFAULT '',
                    calls_json TEXT NOT NULL DEFAULT '[]',
                    triggered_rules_json TEXT NOT NULL DEFAULT '[]',
                    raw_reply TEXT NOT NULL DEFAULT '',
                    cleaned_reply TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            columns = {r["name"] for r in conn.execute("PRAGMA table_info(progress)")}
            if "free_current_act" not in columns:
                conn.execute(
                    "ALTER TABLE progress ADD COLUMN free_current_act INTEGER NOT NULL DEFAULT 1"
                )
            if "free_highest_unlocked_act" not in columns:
                conn.execute(
                    "ALTER TABLE progress ADD COLUMN free_highest_unlocked_act INTEGER NOT NULL DEFAULT 1"
                )
            if "quiz_attempts" not in columns:
                conn.execute(
                    "ALTER TABLE progress ADD COLUMN quiz_attempts TEXT NOT NULL DEFAULT '{}'"
                )
            row = conn.execute(
                "SELECT id FROM profiles WHERE id = ?", (DEFAULT_PROFILE_ID,)
            ).fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO profiles (id, nickname, study_mode, created_at) VALUES (?, ?, ?, ?)",
                    (DEFAULT_PROFILE_ID, "高三考生（預設試用）", "quest", _now_iso()),
                )

    def list_profiles(self) -> list[ProfileOut]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, nickname, study_mode, created_at FROM profiles ORDER BY created_at ASC"
            ).fetchall()
        return [
            ProfileOut(
                id=r["id"],
                nickname=r["nickname"],
                study_mode=r["study_mode"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_profile(self, profile_id: str) -> ProfileOut:
        with self._conn() as conn:
            r = conn.execute(
                "SELECT id, nickname, study_mode, created_at FROM profiles WHERE id = ?",
                (profile_id,),
            ).fetchone()
        if not r:
            raise KeyError(f"Profile '{profile_id}' not found")
        return ProfileOut(
            id=r["id"],
            nickname=r["nickname"],
            study_mode=r["study_mode"],
            created_at=r["created_at"],
        )

    def create_profile(self, nickname: str) -> ProfileOut:
        pid = f"user-{uuid.uuid4().hex[:8]}"
        created = _now_iso()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO profiles (id, nickname, study_mode, created_at) VALUES (?, ?, ?, ?)",
                (pid, nickname.strip(), "quest", created),
            )
        return ProfileOut(id=pid, nickname=nickname.strip(), study_mode="quest", created_at=created)

    def update_study_mode(self, profile_id: str, study_mode: StudyMode) -> ProfileOut:
        profile = self.get_profile(profile_id)
        with self._conn() as conn:
            conn.execute(
                "UPDATE profiles SET study_mode = ? WHERE id = ?",
                (study_mode, profile_id),
            )
        return ProfileOut(
            id=profile.id,
            nickname=profile.nickname,
            study_mode=study_mode,
            created_at=profile.created_at,
        )

    def reset_profile(self, profile_id: str, theme_id: str | None = None) -> None:
        self.get_profile(profile_id)
        with self._conn() as conn:
            if theme_id:
                conn.execute(
                    "DELETE FROM progress WHERE profile_id = ? AND theme_id = ?",
                    (profile_id, theme_id),
                )
                conn.execute(
                    "DELETE FROM chat_messages WHERE profile_id = ? AND theme_id = ?",
                    (profile_id, theme_id),
                )
            else:
                conn.execute("DELETE FROM progress WHERE profile_id = ?", (profile_id,))
                conn.execute("DELETE FROM chat_messages WHERE profile_id = ?", (profile_id,))

    def get_or_init_progress(self, profile_id: str, theme_id: str) -> ProgressStateOut:
        profile = self.get_profile(profile_id)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO progress (
                    profile_id, theme_id, current_act, highest_unlocked_act,
                    completed_quest_acts, passed_quiz_acts, off_target_turns, quiz_results, quiz_attempts
                ) VALUES (?, ?, 1, 1, '[]', '[]', '{}', '{}', '{}')
                """,
                (profile_id, theme_id),
            )
            row = conn.execute(
                "SELECT * FROM progress WHERE profile_id = ? AND theme_id = ?",
                (profile_id, theme_id),
            ).fetchone()

        raw_turns = json.loads(row["off_target_turns"])
        if profile.study_mode == "free":
            current_act = row["free_current_act"]
            highest_unlocked_act = row["free_highest_unlocked_act"]
        else:
            current_act = row["current_act"]
            highest_unlocked_act = row["highest_unlocked_act"]
        return ProgressStateOut(
            profile_id=profile_id,
            theme_id=theme_id,
            study_mode=profile.study_mode,
            current_act=current_act,
            highest_unlocked_act=highest_unlocked_act,
            completed_quest_acts=json.loads(row["completed_quest_acts"]),
            passed_quiz_acts=json.loads(row["passed_quiz_acts"]),
            off_target_turns_by_act={int(k): int(v) for k, v in raw_turns.items()},
            quiz_results=json.loads(row["quiz_results"]),
            quiz_attempts={k: int(v) for k, v in json.loads(row["quiz_attempts"]).items()},
        )

    def save_progress(self, state: ProgressStateOut) -> None:
        if state.study_mode == "free":
            act_columns = "free_current_act = ?, free_highest_unlocked_act = ?"
        else:
            act_columns = "current_act = ?, highest_unlocked_act = ?"
        with self._conn() as conn:
            conn.execute(
                f"""
                UPDATE progress
                SET {act_columns},
                    completed_quest_acts = ?,
                    passed_quiz_acts = ?,
                    off_target_turns = ?,
                    quiz_results = ?,
                    quiz_attempts = ?
                WHERE profile_id = ? AND theme_id = ?
                """,
                (
                    state.current_act,
                    state.highest_unlocked_act,
                    json.dumps(sorted(set(state.completed_quest_acts))),
                    json.dumps(sorted(set(state.passed_quiz_acts))),
                    json.dumps({str(k): v for k, v in state.off_target_turns_by_act.items()}),
                    json.dumps(state.quiz_results),
                    json.dumps(state.quiz_attempts),
                    state.profile_id,
                    state.theme_id,
                ),
            )

    def append_chat_message(
        self,
        profile_id: str,
        theme_id: str,
        act_number: int,
        channel: str,
        character_id: str | None,
        role: str,
        content: str,
        metadata: dict | None = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (
                    profile_id, theme_id, act_number, channel, character_id, role, content, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    theme_id,
                    act_number,
                    channel,
                    character_id,
                    role,
                    content,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    _now_iso(),
                ),
            )

    def list_chat_messages(
        self,
        profile_id: str,
        theme_id: str,
        channel: str | None = None,
        character_id: str | None = None,
    ) -> list[dict]:
        query = "SELECT * FROM chat_messages WHERE profile_id = ? AND theme_id = ?"
        params: list[object] = [profile_id, theme_id]
        if channel:
            query += " AND channel = ?"
            params.append(channel)
        if character_id:
            query += " AND character_id = ?"
            params.append(character_id)
        query += " ORDER BY id ASC"
        with self._conn() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": r["id"],
                "act_number": r["act_number"],
                "channel": r["channel"],
                "character_id": r["character_id"],
                "role": r["role"],
                "content": r["content"],
                "metadata": json.loads(r["metadata_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def append_llm_audit_log(
        self,
        profile_id: str,
        theme_id: str,
        act_number: int,
        channel: str,
        character_id: str | None,
        provider_mode: str,
        model: str,
        calls: list[dict],
        triggered_rules: list[str],
        raw_reply: str,
        cleaned_reply: str,
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO llm_audit_logs (
                    profile_id, theme_id, act_number, channel, character_id,
                    provider_mode, model, calls_json, triggered_rules_json,
                    raw_reply, cleaned_reply, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    theme_id,
                    act_number,
                    channel,
                    character_id,
                    provider_mode,
                    model,
                    json.dumps(calls, ensure_ascii=False),
                    json.dumps(triggered_rules, ensure_ascii=False),
                    raw_reply,
                    cleaned_reply,
                    _now_iso(),
                ),
            )
            return int(cur.lastrowid or 0)

    def list_llm_audit_logs(
        self,
        profile_id: str | None = None,
        theme_id: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        query = "SELECT * FROM llm_audit_logs WHERE 1=1"
        params: list[object] = []
        if profile_id:
            query += " AND profile_id = ?"
            params.append(profile_id)
        if theme_id:
            query += " AND theme_id = ?"
            params.append(theme_id)
        safe_limit = max(1, min(int(limit), 200))
        query += " ORDER BY id DESC LIMIT ?"
        params.append(safe_limit)
        with self._conn() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": r["id"],
                "profile_id": r["profile_id"],
                "theme_id": r["theme_id"],
                "act_number": r["act_number"],
                "channel": r["channel"],
                "character_id": r["character_id"],
                "provider_mode": r["provider_mode"],
                "model": r["model"],
                "calls": json.loads(r["calls_json"]),
                "triggered_rules": json.loads(r["triggered_rules_json"]),
                "raw_reply": r["raw_reply"],
                "cleaned_reply": r["cleaned_reply"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
