# AGENTS.md — 典籍智境開發導覽

> 新對話自動載入的精簡索引，定位後直接讀寫對應片段即可，勿全倉盲讀。

## 工作規則(for Qwen4-35B-a3b)
1. **先診斷不改檔**：收到問題先讀檔分析，用繁體中文回覆「根因、目標檔案與行號、最小修改計畫、驗證指令」，等我確認才改檔。例外：我明說「同步文件」「直接改」「照上面做」時，視為已授權，不必再診斷或再問。
2. **最小修改**：一次只修一個問題；不重構、不改未指定檔案、不新增或升級套件；保留原有中文註解與全形/半形標點。改檔用 edit 工具做局部替換，不整檔重寫；`oldString` 只取能唯一定位的短片段（約 10～40 字），**不要貼整行或整段**（長行也只換需要改的那幾個字）。
3. **編碼與換行**：用 read／edit 工具時，不必檢查 BOM 或 CRLF/LF，也不要為此改用腳本；只有用 PowerShell／Python 腳本讀寫檔案時，才須明確指定 UTF-8 並維持原換行。
4. **防死循環**：同一檔案 edit 失敗超過 2 次，或同一指令重跑 2 次仍無新資訊，立即停止，回報失敗原因與建議方案。edit 失敗時，先用 grep 取回該處最新原文再重試，不要憑記憶重貼大段文字。
5. **驗證收尾**：改程式碼後必須執行 build 或 pytest 並貼出真實輸出；禁止為了通過而刪斷言、放寬條件、加空 try/except。只改 `.md` 文件時，重讀改動處確認即可，不需 git diff、位元組或編碼檢查。
6. **不自行開遊戲**（Memory 會不夠）：禁止執行 `start.bat`、`npm run dev`、`run_server.py`、載入 Ollama 模型。允許 `npm run build`、`pytest`、`validate_theme.py`、`run_eval.py`（mock）。需要實機驗證時，列出操作步驟請我測，並把狀態標為「待實機測」。
7. **讀檔節制**：先 grep 定位，再用 offset／limit 只讀該段；已有行號就直接讀行號附近，不整檔讀 `page.tsx` 等大檔；**也不要用 Read 整份讀交接清單與封存檔**（各約 20 KB）。交接清單只讀最上方「〇、現在先做什麼」與目標 Stage；其餘文件見第 6 節，僅在我詢問時才讀。
8. **文件同步**：我說「只同步進某檔」時，不重新診斷、不重新核對程式碼，只把我給的內容寫入該檔；寫法見第 8 節。**封存檔只新增、不回頭改舊文**；舊文與現況矛盾時以主檔為準，不逐句修正。
9. **想法收斂**：同一個決定想過一輪就選最簡單可行的方案執行，不列多案反覆比較；我已實機確認、已記錄在交接清單的事，不重新驗證。拿不準時只問我一個問題，不要長時間自行推演。完成後只回報「改了哪幾處、驗證結果」，不貼 diff 或全文。
10. **context 警示**：需要再讀大量檔案才能繼續時，先停下來告訴我，建議開新對話；新對話靠本檔與交接清單接續。
11. 症狀描述與程式碼對不上時（例如 UI 文字不存在、找不到對應邏輯），先列出對不上的點並只問我一個問題，不要自行推演多種解讀；每讀完一批檔案只更新結論，不重推前面已排除的假說。

## 1. 系統架構

Next.js 前端（:3000）經 `/api/*` rewrite 呼叫 FastAPI 後端（:8000）；後端含 Orchestrator（角色訪談／Guardrail／導師／測驗）、ThemeRegistry（`themes/*/theme.json`＋認知隔離＋BM25 RAG）、SQLite（`backend/data/app.db`）、LLMProvider（mock／Ollama／Uedu，可熱切換）。

## 2. 專案地圖

- **後端 `backend/`（Python 3.12 + FastAPI + Pydantic v2）**
  - `run_server.py`：啟動入口（`--profile {auto,ollama,uedu,mock}`、`--model`、`--base-url`）；`app/config.py`：設定與 LLM 熱切換；`app/main.py`：`create_app()`。
  - `app/models/{theme,api}.py`：主題包 Schema 與 REST Schema；`app/routers/api.py`：全部 `/api/*` 端點。
  - `app/services/theme_loader.py`：`ThemeRegistry`、認知隔離、BM25 RAG。
  - `app/services/orchestrator.py`：`chat_with_character()`（當幕隔離、簡轉繁、Guardrail、探索任務解鎖）、`chat_with_tutor()`、`submit_quiz()`、`build_summary_report()`。
  - `app/services/llm_client.py`：Mock／Ollama／Uedu Provider、回覆清洗、Fail-Closed 暴雷護欄；`app/services/storage.py`：SQLite。
  - `tools/{validate_theme.py,author_theme.py}`、`evals/run_eval.py`、`tests/test_*.py`。
- **前端 `frontend/`（Next.js 15 + React 19 + Tailwind CSS v4）**
  - `next.config.ts`：`/api/*` rewrite 至後端；`src/types/literary.ts`、`src/lib/api.ts`：型別與 API 封裝。
  - `src/app/page.tsx`：主工作台狀態（主題、存檔、`study_mode`、幕次、分頁、`focusedQuiz`）。
  - `src/components/`：`ClassicalStage`（原典）、`CharacterInterviewPanel`（訪談）、`RelationshipGraphPanel`（圖譜）、`QuizAndReportPanel`（測驗與導師）、`ThemeAuthoringModal`（設定）、`OnboardingBanner`。
- **主題包**：`themes/hongmenyan/theme.json`（5 幕、6 角色；各幕 `quizzes` 已清空，過關靠探索任務；學測題在 `final_quizzes`，共 16 題）與 `themes/_template/`。

## 3. 後端 API 端點速查

全部定義在 `backend/app/routers/api.py`（前綴 `/api`）：`health`、`settings/llm`、`settings/ollama/models`、`themes`（含 `reload`）、`profiles`（含 `mode`、`reset`）、`progress`、`chat/history`、`chat/character`、`chat/tutor`、`quiz/submit`、`acts/advance`、`summary`、`teacher/logs`。需要參數細節時再 grep。

## 4. 常用指令（Windows PowerShell）

- **後端測試（隔離 `.env` 與 DB）**：`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **前端建置檢查**：`cmd /c "cd /d frontend && npm run build"`
- **離線評測／主題驗證**：`backend\.venv\Scripts\python.exe backend\evals\run_eval.py` ／ `backend\.venv\Scripts\python.exe backend\tools\validate_theme.py themes\hongmenyan\theme.json`
- **啟動（僅供我自己用，Agent 不得執行，見規則 6）**：`start.bat`，或後端 `backend\run_server.py --profile {ollama|uedu|mock}`（8000 埠）＋前端 `npm run dev`（3000 埠）。

## 5. 嚴格紅線（所有對話必守）

1. **禁讀／禁輸出 `.env`**：絕不開啟 `.env`；測試保持 `SKIP_DOTENV=1`。
2. **機密不進版控與前端**：`.env`、`backend/data/*.db*` 維持忽略；API 與前端不回傳明文 Key。
3. **繁中與資料來源**：學生介面、Prompt、主題資料一律繁體中文；`SourcedCommentary` 須附 `source`；無關任務勿改 `開發者寫下需求.txt`。

## 6. 進度與文件索引

- **進度以[專案總進度與交接清單.md](file:///d:/antigravity/AI人工智慧導論_期末project/專案總進度與交接清單.md)最上方「〇、現在先做什麼」為準**（Stage 0–6 線性順序），不要在本檔重複記進度。
- **僅在我詢問或內容字面相關時才讀**：[專案交接封存.md](file:///d:/antigravity/AI人工智慧導論_期末project/專案交接封存.md)（已完成項目的診斷細節）、[鴻門宴資料查證清冊.md](file:///d:/antigravity/AI人工智慧導論_期末project/鴻門宴資料查證清冊.md)、[全專案潛在風險與補丁痕跡總覽.md](file:///d:/antigravity/AI人工智慧導論_期末project/全專案潛在風險與補丁痕跡總覽.md)、`開發者寫下需求.txt`。

## 7. 維護本檔

- 增刪檔案／API／指令時，結束前順手更新本檔對應段落。
- 本檔每輪自動載入，目標維持 **9 KB 以內**（絕不超過 `15 KB` / `24 KB` 上限）；長篇細節寫入獨立文件並於此留索引。

## 8. 交接清單寫法（規則 8 的細節）

- **進行中項目 ≤ 5 行**：標題＋狀態、目標、位置（`檔案#L行號`）、驗收。一個 bullet 只講一件事，單行不超過約 200 字（封存檔同樣，長行會讓日後 edit 很貴）。
- **完成一個項目時，只動這四處，每處一次短 edit**：① 主檔 Stage 內該項：刪掉詳細塊，改成一行 `✅ 日期＋一句結論`；② 主檔「〇、現在先做什麼」；③ 附錄索引表該列；④ 封存檔**末尾新增**一個條目（把原詳細塊搬過去，不重寫）。
- **狀態只寫在上述位置**：總覽表與 Stage 標題只寫「階段整體狀態」，不列個別項目編號；第五節只記決策，不記進度。
- **新發現的 bug 另開新編號**，不塞進舊項目；舊項目已修的部分不混寫未修的部分。
- **狀態只用 ⬜ 未開始、🟡 進行中、✅ 完成**；程式已改完但待我實機測，用 🟡 並註明「待實機測」。「〇」與附錄不得互相矛盾。
