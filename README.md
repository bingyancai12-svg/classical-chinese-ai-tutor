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

## 快速啟動（Windows / PowerShell）

### 1. 環境變數設定
複製 `.env.example` 為 `.env`：
- **離線模擬模式（預設，`LLM_MODE=mock`）**：無須任何 API Key，即可透過內建情境感知模擬引擎完整體驗五幕互動、防劇透護欄與評測。
- **即時 API 模式（`LLM_MODE=live`）**：於 `.env` 填入有效的 `UEDU_API_KEY` 並設定 `LLM_MODE=live`（支援 Uedu OpenAI 相容介面 `https://code.uedu.tw/v1`）。

### 2. 啟動後端（FastAPI，統一單一參數或介面切換）

現在三種 AI 引擎（**本機 Ollama** / **學校 Uedu `.env`** / **離線 Mock**）統一為同一個啟動入口與參數 `--profile`，啟動後也可直接在網頁右上角 `⚙` 設定視窗即時熱切換，無需重啟後端：

```powershell
# 預設（依 .env 的 LLM_PROFILE / LLM_MODE 自動決定，進網頁後仍可於右上角 ⚙ 切換）
backend\.venv\Scripts\python.exe backend\run_server.py

# 或直接指定單一參數切換：
backend\.venv\Scripts\python.exe backend\run_server.py --profile ollama   # 本機 Ollama（預設 qwen2.5:3b）
backend\.venv\Scripts\python.exe backend\run_server.py --profile uedu     # 學校 .env Uedu API
backend\.venv\Scripts\python.exe backend\run_server.py --profile mock     # 離線模擬模式
```

若偏好直接使用 `uvicorn`，只需設定單一環境變數 `LLM_PROFILE` 即可：
```powershell
$env:LLM_PROFILE="ollama"; backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

### 3. 啟動前端（Next.js）
```cmd
cd frontend && npm run dev
```
啟動後開啟瀏覽器前往 `http://127.0.0.1:3000`。

---

## 測試、驗證與評測指令

```powershell
# 1. 驗證主題包結構與匯出 JSON Schema
backend\.venv\Scripts\python.exe backend\tools\validate_theme.py themes\hongmenyan\theme.json

# 2. 執行全套後端整合與防護單元測試（Mock 模式）
$env:LLM_MODE="mock"; backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# 3. 執行離線自動化評測腳本（產生 evals/latest_report.json 與 latest_report.md）
$env:LLM_MODE="mock"; backend\.venv\Scripts\python.exe backend\evals\run_eval.py

# 4. 使用 AI 輔助建置工具生成新古文主題包草稿
backend\.venv\Scripts\python.exe backend\tools\author_theme.py --input raw.txt --theme-id chibifu --title 赤壁賦 --output themes\chibifu\theme.json
```

---

## 設計決策檔案

完整的架構訪談決策（含選用／放棄方案、教學研究查證與實作規範）請參閱 [docs/design-decisions.md](docs/design-decisions.md)。
