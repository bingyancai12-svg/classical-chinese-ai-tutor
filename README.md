# 典籍智境｜AI 文學角色互動與高中學測國文學習系統

以《史記·項羽本紀：鴻門宴》為首波示範，結合 **原典錨定（Source Text Grounding）**、**逐幕認知隔離 Multi-Agent**、**雙重防劇透護欄（Two-stage Guardrail）** 與 **高中學測四大素養題庫** 的互動文學學習系統；並採用分層宣告式主題包架構，可無需修改程式碼擴充其他古文作品。

---

## 核心特色與系統設計

1. **原典主幹零改寫 × 視覺雙層標記**
   - 左側舞台忠實呈現《史記》原典、白話語譯與點擊式詞義解析（一詞多義、詞類活用、成語典故、人物性格與敘事筆法）。
   - 右側角色對話明確標註 `💬 AI 角色演繹`，強制綁定可點擊跳轉的原典段落編號（`[HMY-x-xx]`）。
2. **雙學習模式切換**
   - **🎯 任務引導模式**：每幕「原典閱讀 → 角色探索任務（含防卡關推薦提問卡與 2 輪未過自動提示）→ 幕末學測選擇題檢核」解鎖下一幕。
   - **📖 自由探索模式**：全程無阻礙瀏覽五幕與隨時訪談全角色，隨時進行學測模擬總檢核卷。
3. **逐幕認知隔離與雙重防劇透護欄**
   - **Stage 1（確定性程式核對）**：過濾或修正不存在或來自未來幕次的引用編號。
   - **Stage 2（AI 守衛檢查）**：偵測跨陣營秘密（如項羽不知項伯私見張良）或未來史實劇透（如烏江自刎），違規即自動重試修正。
   - **🔍 AI 稽核檢視開關**：預設隱藏保持介面純淨，展示或評審時可開啟檢視即時 Guardrail 與引用追蹤數據。
4. **無改碼擴充其他主題**
   - 支援分層主題包 `themes/<theme_id>/theme.json`：必填核心僅須「分幕原文＋語譯＋注釋＋題庫」，`knowledge_graph`（動態人物關係圖）與 `commentary`（須附明確出處）為選填。
   - 內建 `backend/tools/author_theme.py` AI 輔助草稿建置工具與 `themes/_template/` 空白範本。

---

## 系統前置需求（Prerequisites）

- **Python**：`3.12+`（開發測試環境為 `3.12.3`）
- **Node.js / npm**：`Node.js 20+`（開發測試環境為 `v24.18.1`）
- **AI 模型來源（三選一，啟動後亦可於網頁右上角 `⚙` 熱切換）**：
  1. **離線模擬模式（`mock`）**：無須額外軟體或 API Key，開箱即用。
  2. **本機 Ollama（推薦，免費且免限流）**：安裝 [Ollama](https://ollama.com) 後執行 `ollama pull qwen2.5:3b`（約 1.9 GB）。
  3. **學校 Uedu / OpenAI 相容 API**：於 `.env` 填入有效的 `UEDU_API_KEY`。

---

## 首次安裝（從 `git clone` 開始）

### 1. 下載專案與建立 `.env` 設定檔

```powershell
git clone https://github.com/bingyancai12-svg/classical-chinese-ai-tutor.git
cd classical-chinese-ai-tutor
```

- **Windows（PowerShell / CMD）**：`copy .env.example .env`
- **macOS / Linux**：`cp .env.example .env`

*(預設 `.env` 使用 `LLM_MODE=mock`；若要連線學校 Uedu API，請編輯 `.env` 填入你的 `UEDU_API_KEY` 與 `LLM_MODE=live`。)*

### 2. 安裝後端套件（Python）

- **Windows（PowerShell）**：
  ```powershell
  python -m venv backend\.venv
  backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
  ```
- **macOS / Linux**：
  ```bash
  python3 -m venv backend/.venv
  backend/.venv/bin/python -m pip install -r backend/requirements.txt
  ```

### 3. 安裝前端套件（Next.js）

- **Windows（PowerShell，使用 `npm.cmd` 可避開 `npm.ps1` 執行原則限制）**：
  ```powershell
  cmd /c "cd /d frontend && npm install"
  ```
- **macOS / Linux**：
  ```bash
  cd frontend && npm install && cd ..
  ```

---

## 快速啟動（需開啟兩個終端機視窗）

### 視窗 1：啟動後端（FastAPI，埠 `8000`）

三種 AI 引擎（**本機 Ollama** / **學校 `.env` Uedu API** / **離線 Mock**）已統一為單一啟動參數 `--profile`，啟動後也可隨時在網頁右上角 `⚙` 設定面板熱切換，無須重啟後端：

- **Windows（PowerShell）**：
  ```powershell
  # 預設（依 .env 的 LLM_PROFILE / LLM_MODE 自動判斷，進網頁後仍可於右上角 ⚙ 切換）
  backend\.venv\Scripts\python.exe backend\run_server.py

  # 或直接指定單一參數啟動：
  backend\.venv\Scripts\python.exe backend\run_server.py --profile ollama   # 本機 Ollama（預設 qwen2.5:3b）
  backend\.venv\Scripts\python.exe backend\run_server.py --profile uedu     # 學校 .env Uedu API
  backend\.venv\Scripts\python.exe backend\run_server.py --profile mock     # 離線模擬模式
  ```
- **macOS / Linux**：
  ```bash
  backend/.venv/bin/python backend/run_server.py --profile mock   # 或 ollama / uedu
  ```

若偏好直接使用 `uvicorn`，只需設定單一環境變數 `LLM_PROFILE` 即可：
```powershell
$env:LLM_PROFILE="ollama"; backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

### 視窗 2：啟動前端（Next.js，埠 `3000`）

- **Windows**：
  ```powershell
  cmd /c "cd /d frontend && npm run dev"
  ```
- **macOS / Linux**：
  ```bash
  cd frontend && npm run dev
  ```

啟動後請開啟瀏覽器前往 **`http://127.0.0.1:3000`**（前端會自動將 `/api/*` 代理轉發至 `http://127.0.0.1:8000`，首次使用會自動建立本地資料庫 `backend/data/app.db`）。

---

## 測試、驗證與評測指令

> macOS / Linux 請將 `backend\.venv\Scripts\python.exe` 替換為 `backend/.venv/bin/python`，環境變數改用 `LLM_MODE=mock ...`。

```powershell
# 1. 驗證主題包結構與匯出 JSON Schema
backend\.venv\Scripts\python.exe backend\tools\validate_theme.py themes\hongmenyan\theme.json

# 2. 執行全套後端整合與防護單元測試（Mock 模式）
$env:LLM_MODE="mock"; backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# 3. 執行離線自動化評測腳本（產生 evals/latest_report.json 與 latest_report.md）
$env:LLM_MODE="mock"; backend\.venv\Scripts\python.exe backend\evals\run_eval.py

# 4. 使用 AI 輔助建置工具生成新古文主題包草稿
backend\.venv\Scripts\python.exe backend\tools\author_theme.py --input raw.txt --theme-id chibifu --title 赤壁賦 --output themes\chibifu\theme.json

# 5. 前端型別與建置驗證
cmd /c "cd /d frontend && npm run build"
```

---

## 常見問題排除

- **Windows PowerShell 執行 `npm` 出現「已停用指令碼」安全性錯誤**：請改用 `npm.cmd install` 或 `cmd /c "cd /d frontend && npm run dev"`。
- **切換「本機 Ollama」無回應或找不到模型**：確認桌面 Ollama 服務已啟動且已完成 `ollama pull qwen2.5:3b`，或先在網頁右上角 `⚙` 切回「離線模擬驗證（Mock）」測試。

---

## 專案文件與開發導覽

- 架構訪談與設計決策：[design-decisions.md](design-decisions.md)
- 系統模組地圖與開發規範：[AGENTS.md](AGENTS.md)
- 主題包空白範本與格式說明：[themes/_template/README.md](themes/_template/README.md)
