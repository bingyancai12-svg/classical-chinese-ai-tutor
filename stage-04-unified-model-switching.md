# 階段四：統一三種 AI 模型啟動參數與網頁介面即時熱切換

> 前置階段：[stage-03-live-api-and-ollama-tuning.md](file:///d:/antigravity/AI人工智慧導論_期末project/stage-03-live-api-and-ollama-tuning.md)  
> 相關盲測紀錄：[sub_agent_simulation.md](file:///d:/antigravity/AI人工智慧導論_期末project/sub_agent_simulation.md)

---

## 一、這次解決了什麼問題？

先前想要在「**本機 Ollama**（免費、免限流）」、「**學校 `.env` 的 Uedu API**（雲端大模型）」與「**離線預設模擬（Mock）**」三種模式之間切換時，必須背三套完全不同的 PowerShell 指令、手動改五個環境變數（`SKIP_DOTENV`、`LLM_MODE`、`UEDU_BASE_URL`、`UEDU_MODEL`、`UEDU_API_KEY`），而且每次切換都得關掉後端重新啟動，使用上非常繁瑣。

這次調整把這三條路徑徹底整合成「**同一支啟動指令 ＋ 網頁右上角按鈕直接切換**」，讓你開好一次前後端，就能像換頻道一樣隨時切換要用哪個 AI 引擎。

---

## 二、改了哪些東西？（白話說明＋對應檔案）

### 1. 後端啟動統一成一個 `--profile` 參數
- **新增單一啟動器**（[run_server.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/run_server.py)）：把過去落落長的一串環境變數，簡化成只換 `--profile` 一個選項：
  - 本機 Ollama：`backend\.venv\Scripts\python.exe backend\run_server.py --profile ollama`
  - 學校 `.env` Uedu API：`backend\.venv\Scripts\python.exe backend\run_server.py --profile uedu`
  - 純離線模擬：`backend\.venv\Scripts\python.exe backend\run_server.py --profile mock`
  - 懶得挑也能直接不帶參數啟動（預設 `auto`，依 `.env` 自動決定，進網頁後再隨時改）。
- **分離設定欄位，不再互相覆蓋**（[config.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/config.py)）：
  - 新增統一變數 `LLM_PROFILE`（支援 `auto` / `ollama` / `uedu` / `mock`），同時把 Ollama 專用設定（`OLLAMA_BASE_URL`、`OLLAMA_MODEL`）與學校 Uedu 設定（`UEDU_BASE_URL`、`UEDU_MODEL`、`UEDU_API_KEY`）拆開管理。
  - 好處是即使先用 `--profile ollama` 或 `--profile mock` 啟動，後端仍會默默保留 `.env` 裡的學校 API 金鑰（除非特別設定 `SKIP_DOTENV=1`），稍後在網頁介面切換到 Uedu 時就能直接沿用，也不用擔心舊版 `LLM_MODE` 寫法失效。
- **共用模型建立函式**（[llm_client.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/services/llm_client.py)、[main.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/main.py)）：抽出共用的 `build_llm_provider`，讓「剛啟動」與「執行中熱切換」走同一套建立邏輯。

### 2. 新增後端即時切換 API（免重啟、不外洩金鑰）
在 [api.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/routers/api.py) 與 [models/api.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/models/api.py) 補齊設定查詢與熱切換介面：
- **`GET /api/settings/llm` 與 `PUT /api/settings/llm`**：讓前端讀取目前運作中的引擎（`ollama` / `uedu` / `mock`）、模型名稱，並可在不重啟伺服器的情況下直接替換後端正在使用的模型連線（`orchestrator.llm`）。
  - **安全性與防被擋保護**：回傳給瀏覽器的資料只會標示「是否已載入 `.env` 金鑰（`has_uedu_api_key`）」與來源，**絕不會將 `.env` 或臨時輸入的 API Key 明文傳給前端**；切換設定時也不會擅自對學校 API 發測試請求。
- **`GET /api/settings/ollama/models`**：只有當你在介面上按「偵測本機 Ollama 模型」時，才會向本機 `localhost` / `127.0.0.1` 的 Ollama 查詢已安裝的模型清單（預設設為 2.5 秒逾時，避免卡死）。
- **`GET /api/health`**：多回報目前的 `llm_profile` 與 `active_model`，方便前端一眼確認狀態。

### 3. 網頁右上角直接切換 AI 引擎
- **右上角引擎狀態鈕**（[page.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/app/page.tsx)）：在齒輪按鈕旁邊顯示目前正在跑的引擎（例如 `Ollama · qwen2.5:3b`、`Uedu · uedu-code` 或 `Mock 模擬`），點一下就直接打開設定面板。
- **三合一切換面板**（[ThemeAuthoringModal.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/ThemeAuthoringModal.tsx)、[api.ts](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/lib/api.ts)、[literary.ts](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/types/literary.ts)）：
  - **本機 Ollama**：預設填好 `http://127.0.0.1:11434/v1` 與 `qwen2.5:3b`，按下「偵測本機 Ollama 模型」就會列出電腦裡已下載的模型標籤，點選即可套用。
  - **學校 Uedu API**：自動偵測後端是否已讀到 `.env` 裡的金鑰，有設定就能直接切換；也預留選填的「臨時覆寫 API Key」欄位（只存在記憶體，不寫回硬碟）。
  - **離線模擬驗證（Mock）**：一鍵切回內建離線模擬，免模型、免網路隨時測流程。

### 4. 範例設定檔與使用說明同步更新
- 更新 [`.env.example`](file:///d:/antigravity/AI人工智慧導論_期末project/.env.example) 與 [README.md](file:///d:/antigravity/AI人工智慧導論_期末project/README.md)，讓新環境設定檔與操作教學跟新的 `--profile` / `LLM_PROFILE` 寫法一致。

---

## 三、修改後的驗證結果

- **後端單元與整合測試**（新增 [test_api_e2e.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/tests/test_api_e2e.py) 的 `LLM_PROFILE` 預設解析、熱切換與不外洩金鑰測試）：`pytest backend\tests -v` 共 **18 項全數通過**（`1.23s`）。
- **統一啟動器參數檢查**：`backend\.venv\Scripts\python.exe backend\run_server.py --help` 正常顯示說明並結束（code 0）。
- **前端編譯與型別檢查**：`cd /d frontend && npm run build` 編譯、Lint 與 TypeScript 檢查全數通過（code 0）。
