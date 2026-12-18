# AGENTS.md — 典籍智境開發導覽

> 新對話自動載入的精簡索引，定位後直接讀寫對應片段即可，勿全倉盲讀。

## 工作規則(for small model)
1. 預設先診斷不改檔：收到問題後只能先讀檔分析，用繁體中文回覆「根因、目標檔案與行號、最小修改計畫、驗證指令」，等我確認後才允許修改檔案。
2. 最小修改原則：一次只修改一個檔案，禁止順手重構、禁止改動未指定檔案、禁止新增或升級套件，並保留原有中文註解、全形/半形標點與換行格式（CRLF/LF）。
3. 編碼規範：在 Windows 執行腳本或指令讀寫檔案時，一律明確指定 UTF-8 編碼。
4. 防死循環：同一個檔案若 `edit` 失敗超過 2 次，立即停止重試並回報失敗原因與建議方案（不要原地重複相同參數）。
5. 驗證收尾：每次改檔後必須執行語法檢查或測試指令並貼出真實輸出；禁止為了讓測試通過而刪除斷言、放寬條件或加入空 try/except 吞掉錯誤。
6. 不能自行開啟遊戲進行測試，Memory會不夠

## 1. 系統架構

```text
Browser (:3000, Next.js 15 frontend/src/app/page.tsx)
  └─ /api/* rewrite ─▶ FastAPI (:8000, backend/app/main.py)
                          ├─ OrchestratorService (角色訪談 / Guardrail / 導師 / 測驗)
                          ├─ ThemeRegistry (themes/*/theme.json + 認知隔離 / BM25 RAG)
                          ├─ StorageService (SQLite: backend/data/app.db)
                          └─ LLMProvider (mock / 本機 Ollama / Uedu API，可熱切換)
```

## 2. 專案地圖

- **後端 `backend/`（Python 3.12 + FastAPI + Pydantic v2）**
  - `backend/run_server.py`：統一啟動入口（`--profile {auto,ollama,uedu,mock}`、`--model`、`--base-url`）。
  - `backend/app/config.py`：`Settings`、`get_settings()`、`with_runtime_llm()`（`LLM_PROFILE`，分離 `OLLAMA_*` 與 `UEDU_*`）。
  - `backend/app/main.py`：`create_app()` 初始化元件並掛載路由。
  - `backend/app/models/theme.py` / `api.py`：主題包 Schema（`ThemePack`, `CharacterProfile` 含 `first_person_pronouns` 等）與 REST Schema。
  - `backend/app/routers/api.py`：全部 `/api/*` 端點。
  - `backend/app/services/theme_loader.py`：`ThemeRegistry`、知識圖譜過濾、`build_epistemic_context()`、BM25 RAG（`<=24` 段全注入）。
  - `backend/app/services/orchestrator.py`：`chat_with_character()`（當幕隔離 + 確定性簡轉繁檢查 + AI Guardrail + 引用校驗）、`chat_with_tutor()`、`submit_quiz()`、`build_summary_report()`。
  - `backend/app/services/llm_client.py`：`MockLLMProvider`、`OpenAIUeduProvider`（Ollama `num_ctx=8192` + `json_object`、`_build_first_person_guidance()`、`_sanitize_llm_reply()`、Fail-Closed `check_spoiler_guardrail()`）、`_sanitize_generated_theme()`。
  - `backend/app/services/storage.py`：SQLite `profiles` / `progress` / `chat_messages`。
  - `backend/tools/{validate_theme.py,author_theme.py}`、`backend/evals/run_eval.py`、`backend/tests/{conftest.py,test_*.py}`。
- **前端 `frontend/`（Next.js 15 + React 19 + Tailwind CSS v4）**
  - `frontend/next.config.ts`：`/api/:path*` rewrite 至 `BACKEND_INTERNAL_URL`（預設 `http://127.0.0.1:8000`）。
  - `frontend/src/types/literary.ts` & `frontend/src/lib/api.ts`：型別與 `literaryApi`。
  - `frontend/src/app/page.tsx`：主工作台狀態（主題、存檔、`study_mode`、幕次、分頁、`focusedQuiz`、LLM 熱切換）。
  - `frontend/src/components/`：`ClassicalStage.tsx`（原典點讀）、`CharacterInterviewPanel.tsx`（訪談）、`RelationshipGraphPanel.tsx`（SVG 圖譜）、`QuizAndReportPanel.tsx`（測驗與導師）、`ThemeAuthoringModal.tsx`（設定與指南）、`OnboardingBanner.tsx`。
- **主題包與交接文件**
  - `themes/hongmenyan/theme.json`（5 幕、6 角色、13 題）與 `themes/_template/`。
  - 進度與需求主檔：優先[專案總進度與交接清單.md](file:///d:/antigravity/AI人工智慧導論_期末project/專案總進度與交接清單.md)、使用者詢問或目前進度需要時[鴻門宴資料查證清冊.md](file:///d:/antigravity/AI人工智慧導論_期末project/鴻門宴資料查證清冊.md)、使用者詢問或目前進度需要時[全專案潛在風險與補丁痕跡總覽.md](file:///d:/antigravity/AI人工智慧導論_期末project/全專案潛在風險與補丁痕跡總覽.md)、詢問時才讀`開發者寫下需求.txt`。

## 3. 後端 API 端點速查（前綴 `/api`）

| 類別 | 端點 |
| :--- | :--- |
| 健康與 LLM 設定 | `GET /api/health`、`GET / PUT /api/settings/llm`、`GET /api/settings/ollama/models` |
| 主題包 | `GET /api/themes`、`GET /api/themes/{theme_id}`、`POST /api/themes/reload` |
| 存檔與進度 | `GET / POST /api/profiles`、`PATCH /api/profiles/{id}/mode`、`POST /api/profiles/{id}/reset`、`GET /api/progress/{profile_id}/{theme_id}` |
| 對話與護欄 | `GET /api/chat/history/{profile_id}/{theme_id}`、`POST /api/chat/character`、`POST /api/chat/tutor` |
| 測驗與統計 | `POST /api/quiz/submit`、`POST /api/acts/advance`、`GET /api/summary/{profile_id}/{theme_id}` |

## 4. 常用啟動與測試指令（Windows PowerShell）

- **後端（8000 埠）**：`backend\.venv\Scripts\python.exe backend\run_server.py --profile {ollama|uedu|mock}`
- **前端（3000 埠）**：`cmd /c "cd /d frontend && npm run dev"`（建置檢查：`npm run build`）
- **後端測試（隔離 `.env` 與 DB）**：`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **離線評測／主題驗證**：`backend\.venv\Scripts\python.exe backend\evals\run_eval.py` ／ `validate_theme.py themes\hongmenyan\theme.json`

## 5. 嚴格紅線（所有對話必守）

1. **禁讀／禁輸出 `.env`**：絕不開啟 `.env`；測試保持 `SKIP_DOTENV=1`。
2. **機密不進版控與前端**：`.env`、`backend/data/*.db*` 維持忽略；API 與前端不回傳明文 Key。
3. **繁中與資料來源**：學生介面、Prompt、主題資料一律繁體中文；`SourcedCommentary` 須附 `source`；無關任務勿改 `開發者寫下需求.txt`。

## 6. 目前進度與待辦索引

- **已完成（待實機模型實測）**：Stage 1（`6e92159`）與 `run_server.py` `.env` 覆寫修正（`a1857a6`）。
- **Stage 1.5（進行中）**：詳見 [專案總進度與交接清單.md](file:///d:/antigravity/AI人工智慧導論_期末project/專案總進度與交接清單.md) 與 [鴻門宴資料查證清冊.md](file:///d:/antigravity/AI人工智慧導論_期末project/鴻門宴資料查證清冊.md)（原文／詞註／考題待人工核定、`theme.py` `validate_references()` 與 `author_theme.py` 待修、`theme.json` 未改寫）。
- **Stage 2+ 與技術債**：導師模型對齊、防洗分／防抄捷徑、教師／學生介面分離、結算重構與前後端硬編碼清理，詳見交接清單與 [全專案潛在風險與補丁痕跡總覽.md](file:///d:/antigravity/AI人工智慧導論_期末project/全專案潛在風險與補丁痕跡總覽.md)。

## 7. 邊開發邊維護規範

- 增刪檔案／API／指令或完成待辦時，結束前順手更新本檔對應段落。
- **維持低 Context 負荷**：本檔每輪自動載入，目標維持 **5 KB 以內**（絕不超過 `15 KB` / `24 KB` 上限），長篇細節請寫入獨立文件並於此留索引。
