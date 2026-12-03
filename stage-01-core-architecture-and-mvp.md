# 階段一：系統架構建置、〈鴻門宴〉教材與 MVP 離線全通驗證

> 前置階段（`/grill-me` 需求訪談與 Q1–Q15 架構決策）請參閱 [design-decisions.md](file:///d:/antigravity/AI人工智慧導論_期末project/docs/design-decisions.md)。

**一句話看懂這階段做了什麼**：把整套網站的「骨架、教材與核心大腦」從零做出來——在不讀取真實 API 金鑰、不花半毛錢的前提下，用內建的「模擬回覆引擎（Mock 模式）」讓整個系統從後端邏輯到網頁畫面全部跑通並通過驗證。

---

## 一、階段目標

依據設計訪談定案的藍圖，建立一套可以**完整體驗〈鴻門宴〉、隨時問角色、做學測題、還能無改碼新增其他古文**的最小可行系統（MVP），並先用預設模擬回覆取代真實 AI 連線來驗證所有功能與防呆邏輯。

---

## 二、核心工作與完成項目

### 1. 開發環境與機密保護設定
- 確認電腦已具備執行環境：`Python 3.12.3`、`Node v24.18.1`、`npm 11.16.0`。
- 更新環境變數範例檔 [.env.example](file:///d:/antigravity/AI人工智慧導論_期末project/.env.example)，清楚區分「離線模擬模式（`LLM_MODE=mock`）」與「真實連線模式（`LLM_MODE=live`）」。
- 在系統設定檔 [config.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/config.py) 加入安全開關（`SKIP_DOTENV=1` 與預設 `mock` 模式），確保測試期間完全不會偷讀 `.env` 裡的私人金鑰。

### 2. 建立「可擴充古文教材格式」與〈鴻門宴〉五幕內容
- **訂立教材檢查標準**（[theme.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/models/theme.py)）：建立自動檢查規則（`ThemePack` Pydantic v2 模型），採「必填極簡、進階選填」設計——一般作品只要填好原文、白話語譯、字詞注釋、探索任務與選擇題就能運作；「人物關係網」和「名家賞析（且規定必須註明可靠出處 `source`）」則為選填，大幅降低未來老師或一般人新增主題的門檻。
- **校對並完成〈鴻門宴〉教材**（[theme.json](file:///d:/antigravity/AI人工智慧導論_期末project/themes/hongmenyan/theme.json)）：
  - 對照《史記·項羽本紀》修正古文繁體字形細節（如 `斗卮酒`、`衛士仆地`、`豈敢反乎`、`切而啗之`），收錄 **5 幕、20 段原典與白話對譯、6 名核心角色、8 條人物關係線、13 題涵蓋學測四大考點的單選與多選題**。
- **準備空白擴充範本**（[themes/_template/](file:///d:/antigravity/AI人工智慧導論_期末project/themes/_template/README.md)）：提供 [theme.template.json](file:///d:/antigravity/AI人工智慧導論_期末project/themes/_template/theme.template.json) 與格式規格書 [theme.schema.json](file:///d:/antigravity/AI人工智慧導論_期末project/themes/_template/theme.schema.json)，照填即可新增〈赤壁賦〉、〈出師表〉等篇章。

### 3. 後端核心引擎與「雙重防劇透護欄」
- **原文聰明撈取與記憶隔離**（[theme_loader.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/services/theme_loader.py)）：
  - **原文不腰斬（結構化檢索）**：像〈鴻門宴〉這類短篇，直接把截至該幕的原文完整交給 AI（`full_visible_act_injection`）；未來遇到超長古文時，才改用只以「完整句段」為單位挑選相關段落的檢索方式（CJK 單／雙元詞 `BM25 RAG`），絕不把一句古文從中間切斷。
  - **角色記憶過濾（`build_epistemic_context`）**：確保每個角色只看得到「截至這一幕、且依他身分理應知道的事」（例如項羽不知道項伯偷偷跑去救張良）。
- **離線模擬與真實 API 雙軌切換**（[llm_client.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/services/llm_client.py)）：建立統一介面（`LLMProvider`），底層同時支援免金鑰的預設情境模擬引擎（`MockLLMProvider`）與真實連線引擎（`OpenAIUeduProvider`）。
- **兩道安全檢查＋學習進度管理**（[orchestrator.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/services/orchestrator.py)）：
  - **第一關（程式檢查出處）**：核對 AI 回覆附帶的原文編號（`cited_segment_ids`）是不是真實存在於前面已演出的段落，剔除瞎編或超前幕次的編號。
  - **第二關（防劇透守衛）**：先做禁忌關鍵字掃描，再請審查員檢查回覆是否暴雷或答應學生改寫歷史結局；抓到違規會自動退回讓角色重寫一次（`RETRIED_AND_FIXED`），若重寫還是違規就直接切換為安全保守回覆（`BLOCKED_FALLBACK`）。
  - **防卡關與弱項診斷**：在任務模式下，若學生問偏 2 輪還沒過關，自動跳出提示協助推進；答完測驗後自動統計「字詞活用／一詞多義、成語典故／修辭、人物性格／筆法、情節推論」四個學測維度的掌握度。
- **進度存檔與網頁介面接口**（[storage.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/services/storage.py)、[api.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/routers/api.py)）：用本地資料庫（SQLite）記住學生暱稱存檔、兩種學習模式切換、對話紀錄與一鍵重置功能。

### 4. 小工具與自動化品質檢測
- **格式檢查小工具**（[validate_theme.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/tools/validate_theme.py)）：一鍵檢查新做好的古文教材格式有沒有寫錯。
- **AI 輔助草稿產生器**（[author_theme.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/tools/author_theme.py)）：把一篇原始古文 `.txt` 丟進去，就能自動拆成各幕草稿，供老師人工審校後直接啟用。
- **自動化評測腳本**（[run_eval.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/evals/run_eval.py)）：自動測試防劇透成功率、引據正確率與防卡關機制，產出實驗數據報告 [latest_report.md](file:///d:/antigravity/AI人工智慧導論_期末project/backend/evals/latest_report.md) 與 [latest_report.json](file:///d:/antigravity/AI人工智慧導論_期末project/backend/evals/latest_report.json) 供期末簡報引用。

### 5. 網頁互動書院初版建置
- 使用 Next.js 建置左右雙欄互動介面：左邊呈現原典、白話語譯與點擊詞義卡（[ClassicalStage.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/ClassicalStage.tsx)），右邊切換「1對1 角色訪談」、「動態人物關係圖」、「學測測驗」與「國文導師與診斷報告」（[page.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/app/page.tsx) 等元件），並加上預設隱藏的「AI 稽核檢視」開關（[ThemeAuthoringModal.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/ThemeAuthoringModal.tsx)）。

---

## 三、過程中抓到並修好的關鍵問題

1. **詞註分類名稱不統一**：原寫法把「史記筆法」寫死，不利未來擴充其他朝代作品，已統一調整為通用分類 `人物性格與敘事筆法`。
2. **第 2 幕標題意外劇透**：自動化評測抓到系統在拒絕回答或護欄保底訊息中，不小心印出「第二幕｜項伯夜訪與張良定策」這個標題，反而把「項伯夜訪」四個字漏給了不該知情的項羽；已改為只顯示第幾幕時序，不讓標題洩底。
3. **剛開網頁或重置時的「搶存檔」當機（`HTTP 500`）**：實機打開瀏覽器時，畫面會同時發送「讀取進度」與「讀取診斷報告」兩個請求，兩邊在同一瞬間搶著替新使用者建立預設進度而互撞報錯（`sqlite3.IntegrityError`）。已改為「若已有紀錄就安全略過（`INSERT OR IGNORE`）」，並補寫 16 人同時搶建存檔的測試確認不再出錯。
4. **自由模式往回看時「未來對話」跑進前幕**：若學生在自由模式先去第 5 幕聊完再跳回第 1 幕，原本會把第 5 幕聊過的內容一起送給第 1 幕的角色參考。已加上過濾（只帶入 `<= 當前幕數` 的對話歷史），並寫好測試把關。
5. **診斷總評太早誇獎**：原本只要作答的題目全對，即使還有兩個維度根本沒考過，總評也會顯示「已全面精熟四大維度」；已修正為會主動提醒哪些維度「尚未測驗」。

---

## 四、本階段驗收結果

- **教材格式檢查**（`validate_theme.py`）：通過（5 幕、20 段原文、6 名角色、13 題、含人物關係網）。
- **自動化程式測試**（`pytest`）：**15 項測試全部通過**（耗時 `0.77s`）。
- **自動化安全與效果評測**（`run_eval.py`）：
  - 防劇透防禦率：**100.0% (6/6)**
  - 原典編號引用有效率：**100.0%**
  - 第一／二關攔截重試與偽造編號過濾率：**100.0%**
  - 模式一任務過關判定率：**100.0% (12/12)**
  - 結構化 RAG 不斷句完整率：**100% PASS**
- **網頁建置與瀏覽器實機點擊**：前後端串接與所有操作請求全部正常（`200 OK`，無 500 錯誤）。
