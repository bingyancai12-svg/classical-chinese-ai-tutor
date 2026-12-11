# AGENTS.md — 典籍智境（AI 文學角色互動與高中學測國文學習系統）開發導覽

> **給無記憶新對話的快速上手指南**：本檔案會在每次新對話開始時自動載入，目的是讓你**不需重新掃描整份專案**即可精準定位檔案與執行改動。請在每次開發結束前**同步維護本檔案**（規則見第 7 節）。

---

## 1. 系統定位與整體架構

以《史記·項羽本紀：鴻門宴》五幕為示範，結合 **原典錨定（Source Grounding）**、**逐幕認知隔離角色扮演**、**雙重防劇透護欄** 與 **高中學測四大素養題庫** 的教育互動系統；支援透過 JSON 主題包無改碼擴充其他古文作品。

```text
Browser (http://127.0.0.1:3000)
  └─ Next.js 15 App (frontend/src/app/page.tsx)
       └─ /api/* Next.js rewrite ─▶ FastAPI (http://127.0.0.1:8000, backend/app/main.py)
                                     ├─ OrchestratorService (角色對話 / Guardrail / 導師 / 測驗診斷)
                                     ├─ ThemeRegistry (載入 themes/*/theme.json + 認知隔離/BM25 RAG)
                                     ├─ StorageService (SQLite: backend/data/app.db)
                                     └─ LLMProvider (mock / 本機 Ollama / 學校 Uedu API，可熱切換)
```

---

## 2. 專案地圖（直接跳轉，勿全倉盲讀）

### 後端 `backend/`（Python 3.12 + FastAPI + Pydantic v2）
- `backend/run_server.py`：統一啟動入口，支援 `--profile {auto,ollama,uedu,mock}`、`--model`、`--base-url`、`--host`、`--port`、`--reload`。
- `backend/app/config.py`：`Settings` 與 `get_settings()`；統一變數 `LLM_PROFILE`，分離 `OLLAMA_*` 與 `UEDU_*` 設定；`with_runtime_llm()` 支援免重啟切換。
- `backend/app/main.py`：`create_app()` 初始化 `ThemeRegistry`、`StorageService`、`build_llm_provider()`、`OrchestratorService`。
- `backend/app/models/theme.py`：宣告式主題包 Schema（`ThemePack`, `CharacterProfile` 含選填 `first_person_pronouns`, `Act`, `TextSegment`, `VocabAnnotation`, `QuizQuestion`, `KnowledgeGraphConfig`, `ForbiddenSpoiler` 等）。
- `backend/app/models/api.py`：REST Request/Response Schema（含 `LLMRuntimeConfigOut`, `LLMRuntimeUpdateRequest`, `OllamaModelsOut`, `GuardrailAuditTrace` 等）。
- `backend/app/routers/api.py`：全部 `/api/*` 路由定義（見第 3 節）。
- `backend/app/services/theme_loader.py`：`ThemeRegistry`、漸進式知識圖譜過濾、整段式不切半 RAG（`<= 24` 段全注入，`> 24` 段用 CJK unigram+bigram BM25）與 `build_epistemic_context()`。
- `backend/app/services/orchestrator.py`：`OrchestratorService` 核心編排：
  - `chat_with_character()`：依當幕嚴格隔離歷史對話 → 先確定性敏感詞檢查（含 `normalize_zh()` 簡轉繁）→ AI Stage 2 防劇透 Guardrail（違規重試 1 次，仍違規回保守 fallback）→ Stage 1 引用過濾/自動補附 → 任務達成判定與防卡關提示（未過 2 輪顯示 `hint`）。
  - `chat_with_tutor()`：帶入當幕原典與已審校詞註解析（可帶 `quiz_id` 上下文）。
  - `submit_quiz()` / `build_summary_report()`：批改客觀題並統計學測四維度。
- `backend/app/services/llm_client.py`：`LLMProvider` 介面、`MockLLMProvider`（離線確定性引擎）、`OpenAIUeduProvider`（Ollama 自動設 `num_ctx=8192` + `json_object`；內建 `_build_first_person_guidance()`、`_sanitize_llm_reply()` 輸出清洗、Fail-Closed `check_spoiler_guardrail()`）、`build_llm_provider()`、`_sanitize_generated_theme()`。
- `backend/app/services/storage.py`：SQLite 持久化（`profiles`、`progress`、`chat_messages` 三表；預設試用檔 `guest-default`）。
- `backend/tools/`：`validate_theme.py`（驗證 JSON 與匯出 Schema）、`author_theme.py`（AI 輔助生成新主題草稿）。
- `backend/evals/run_eval.py`：離線評測腳本（輸出 `latest_report.json` / `latest_report.md`）。
- `backend/tests/`：`conftest.py`（強制 `SKIP_DOTENV=1` 與 `LLM_MODE=mock` 隔離測試）、`test_api_e2e.py`、`test_orchestrator_guardrail.py`、`test_theme_and_rag.py`、`test_tools_and_evals.py`。

### 前端 `frontend/`（Next.js 15 + React 19 + Tailwind CSS v4）
- `frontend/next.config.ts`：將 `/api/:path*` rewrite 至 `BACKEND_INTERNAL_URL`（預設 `http://127.0.0.1:8000`）。
- `frontend/src/types/literary.ts`：與後端對應的 TypeScript 型別（含 `ThemePack`、`LLMRuntimeConfig` 等）。
- `frontend/src/lib/api.ts`：封裝 `literaryApi` 所有 `fetch("/api/...")` 請求。
- `frontend/src/app/page.tsx`：主工作台，管理主題、學生存檔、`study_mode`（`quest`/`free`）、幕次、右欄分頁（`interview`/`graph`/`quiz`/`tutor`）、`focusedQuiz`、以及 `LLMRuntimeConfig` 熱切換狀態。
- `frontend/src/components/ClassicalStage.tsx`：左側古文原典舞台（語譯開關、底線關鍵字點讀卡片、引用高亮捲動）。
- `frontend/src/components/CharacterInterviewPanel.tsx`：角色 1 對 1 訪談、推薦提問卡、任務進度條與（選開）AI 安全稽核 trace。
- `frontend/src/components/RelationshipGraphPanel.tsx`：SVG 人物關係圖譜（依幕次漸進解鎖關係邊）。
- `frontend/src/components/QuizAndReportPanel.tsx`：`QuizPanel`（單/多選測驗與錯題詳解）＋ `TutorAndSummaryPanel`（學測四維度診斷卡與國文導師對話）。
- `frontend/src/components/ThemeAuthoringModal.tsx`：`SettingsAndGuideModal`，內含 **Mock / Ollama / Uedu 三合一熱切換器**、本機 Ollama 模型偵測、評審稽核開關與教師建置指南。
- `frontend/src/components/OnboardingBanner.tsx`：可收合新手導覽與登場人物卡。

### 主題包與歷史文件
- `themes/hongmenyan/theme.json`：鴻門宴 5 幕主教材（6 位角色、13 題學測題、知識圖譜與禁忌劇透設定）。
- `themes/_template/`：新古文空白範本與 Schema。
- 參考文件與原始資料（需要歷史脈絡或細節時再讀）：**`專案總進度與交接清單.md`（無記憶交接與全進度主檔）**、`鴻門宴資料查證清冊.md`、`設計思路.md`、`第一階段_建系統紀錄.md`、`第二階段_改善UI.md`、`第三階段_引入API_qwen3b調優.md`、`第四階段_統一開啟方式與指定模型.md`、`無記憶agent遊玩吐槽.md`、`全專案潛在風險與補丁痕跡總覽.md`、`開發者寫下需求.txt`、`要匯入data.txt`、`鴻門宴原文.txt`。

---

## 3. 後端 API 端點速查（前綴 `/api`）

| 方法與路徑 | 用途 |
| :--- | :--- |
| `GET /api/health` | 健康檢查，回傳 `llm_mode`, `llm_profile`, `active_model`, `themes_loaded` |
| `GET /api/settings/llm` | 讀取目前 LLM 設定與 Uedu 金鑰是否已載入（**不回傳明文 Key**） |
| `PUT /api/settings/llm` | 即時熱切換 `mock` / `ollama` / `uedu` 與模型參數（免重啟後端） |
| `GET /api/settings/ollama/models` | 僅於使用者點擊時查詢本機 Ollama（`localhost`/`127.0.0.1`）已安裝模型 |
| `GET /api/themes` / `GET /api/themes/{theme_id}` / `POST /api/themes/reload` | 取得主題清單、詳情與逐幕可見圖譜、重載 `themes/` |
| `GET / POST /api/profiles`、`PATCH /api/profiles/{id}/mode`、`POST /api/profiles/{id}/reset` | 學生存檔管理、切換 `quest`/`free` 模式、重置單篇進度 |
| `GET /api/progress/{profile_id}/{theme_id}` | 讀取目前幕次、解鎖進度、任務與測驗成績 |
| `GET /api/chat/history/{profile_id}/{theme_id}` | 讀取角色或導師歷史對話 |
| `POST /api/chat/character` | 角色訪談（經認知隔離 + 兩階段防劇透護欄 + 引用校驗） |
| `POST /api/chat/tutor` | 國文導師問答（錨定本幕原典與已審校詞註，可附 `quiz_id`） |
| `POST /api/quiz/submit`、`POST /api/acts/advance`、`GET /api/summary/{profile_id}/{theme_id}` | 送出測驗評分、推進幕次、產生學測四大維度掌握度報告 |

---

## 4. 常用開發、啟動與測試指令（Windows PowerShell）

- **啟動後端（埠 8000，統一使用 `--profile`）**：
  - `backend\.venv\Scripts\python.exe backend\run_server.py --profile ollama`（本機 Ollama，預設 `qwen2.5:3b`）
  - `backend\.venv\Scripts\python.exe backend\run_server.py --profile uedu`（讀取 `.env` Uedu API）
  - `backend\.venv\Scripts\python.exe backend\run_server.py --profile mock`（離線模擬）
  - 或不帶 `--profile` 啟動後，於網頁右上角設定視窗熱切換。
- **啟動前端（埠 3000）**：`cmd /c "cd /d frontend && npm run dev"`（或先 `npm run build` 後 `npm run start`）。
- **後端全套測試（不碰 `.env` 與正式 DB）**：`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **離線安全與引用評測**：`backend\.venv\Scripts\python.exe backend\evals\run_eval.py`
- **驗證主題包**：`backend\.venv\Scripts\python.exe backend\tools\validate_theme.py themes\hongmenyan\theme.json`
- **前端型別與建置驗證**：`cmd /c "cd /d frontend && npm run build"`

---

## 5. 嚴格紅線（所有對話必守）

1. **禁止讀取或輸出 `.env`**：絕不以任何工具打開 `.env`；測試或離線驗證請保持 `SKIP_DOTENV=1`（`tests/conftest.py` 已預設隔離）。
2. **保護機密不進版控與前端**：`.env` 與 `backend/data/*.db*` 由 `.gitignore` 排除；API 回應與前端狀態不得出現明文 API Key。
3. **語言與教材格式**：面向學生的介面、Prompt 與主題資料一律使用**繁體中文**；`SourcedCommentary` 若填寫必須附明確 `source`；無關任務時不要擅自修改 `開發者寫下需求.txt`。

---

## 6. 已知待改善問題與交接索引（開發前必讀主清單）

> **所有未完成修改、最新需求同步（`開發者寫下需求.txt` 1～15 條）與無記憶交接 SOP，完整維護於 [專案總進度與交接清單.md](file:///d:/antigravity/AI人工智慧導論_期末project/專案總進度與交接清單.md) 與 [鴻門宴資料查證清冊.md](file:///d:/antigravity/AI人工智慧導論_期末project/鴻門宴資料查證清冊.md)**。

- **已完成（待真實模型實測）**：Stage 1（跨幕角色歷史隔離、簡轉繁敏感詞攔截、移除 `quest_feedback`、劉邦與張良早洩修正、`first_person_pronouns`、JSON 佔位清理與清洗、Guardrail Fail-Closed），以及 `a1857a6` 修正 `run_server.py` 不帶 `--profile` 時會覆寫 `.env` 之 Bug。
- **Stage 1.5（進行中，待人工複核確認）**：已產出 `鴻門宴資料查證清冊.md`，但原文、教育部辭典詞註與學測真題／自編題方針**尚未人工核對定案**，第 3 幕是否加入「項莊」尚未定案，且 **`theme.py` `validate_references()` 漏檢與 `author_theme.py` 舊模式檢查 Bug 尚未修**、`theme.json` 尚未改寫。
- **Stage 2 / 後續高優先待辦（詳見交接清單）**：導師模型對齊角色做法（獨立知識上下文＋對話記憶＋需求 #11 範疇 Guardrail）、防抄捷徑規則（#7：推薦提問與「問導師這題」錯後顯示／不洗分）、學生與教師介面分離（#8）、教師後端 Prompt/Response/Rule Log 檢視（#12）、換幕回訪談分頁（#5）、移除賞析／考點預測（#14）與移除四維度並補結算畫面（#9, #15）、測驗是否全移至結尾（#13），以及前端狀態與通用化技術債。

---

## 7. 邊開發邊維護規範（Mandatory Maintenance Rule）

任何對話在完成以下類型改動後，**結束前必須順手更新本 `AGENTS.md` 對應段落**：
1. **檔案／模組增刪或改名** → 更新第 2 節專案地圖。
2. **API 端點、Schema、環境變數或啟動／測試指令變更** → 更新第 3、4 節。
3. **完成第 6 節待改善項目或發現新的系統性限制** → 從待改善索引移除已解決項目或補充新現況。
4. **維持精簡上限**：`AGENTS.md` 是自動常駐規則，請保持高密度條列與精簡篇幅（建議維持 **15 KB 以內**、絕不超過 Antigravity `24 KB` 單檔上限），長篇詳細討論請寫入獨立報告再於此留一行索引。
