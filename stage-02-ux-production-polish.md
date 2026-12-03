# 階段二：正式上線級 UX／介面打磨與零重疊視覺驗證

> 前置階段：[stage-01-core-architecture-and-mvp.md](file:///d:/antigravity/AI人工智慧導論_期末project/stage-01-core-architecture-and-mvp.md)

---

## 一、階段目標

第一版的畫面功能雖然齊全，但看起來還像「給工程師測試的展示原型」（頂部按鈕擠成兩排、技術標籤外露、介面雜訊偏多）。這階段的目標是把畫面和互動動線修整得**更直覺好懂（User Friendly）、像一套真正能讓高中生與老師直接使用的正式網站**，同時修掉關係圖文字重疊等視覺瑕疵。

---

## 二、核心工作與完成項目

### 1. 收起工程字眼，打造清爽單列頂部導覽列
- 重新整理 [page.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/app/page.tsx) 上方選單：
  - 把原本直接掛在首頁的 `(mock)` 測試字樣、大型 `AI 稽核檢視` 紫色按鈕與擴充指南按鈕收起來，頂部只保留一般使用者真正需要的控制項：**「典籍智境」標題 ＋ 課文選單 ＋「`🎯 闖關學習｜📖 自由閱讀`」模式開關 ＋ 學生存檔下拉選單 ＋ `⚙` 設定齒輪**。
  - 把評審或老師才需要用到的**「AI 安全稽核檢視開關」**、後端模式狀態與**「新增主題指南」**統一收進 `⚙` 設定視窗（[ThemeAuthoringModal.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/ThemeAuthoringModal.tsx)），平常不干擾學生專心閱讀。
  - 把「切換存檔」、「新增學生暱稱」與「重置進度」整合進同一個頭像下拉選單，操作完成後會在右下角跳出輕巧提示條（Toast）。

### 2. 加入「首次使用導覽」與不用上下跑來跑去的雙欄排版
- 新增「跨時空研讀導覽卡」（[OnboardingBanner.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/OnboardingBanner.tsx)）：
  - 用三步驟圖示清楚告訴第一次打開網頁的人怎麼玩，並在右側放上六位登場人物頭像卡，點頭像就能直接切換進去聊天。
  - 點「收合導覽」後瀏覽器會記住偏好（存於 `localStorage`），之後隨時點頂部的「導讀」就能再打開。
- 將五幕進度條改為圓圈編號樣式，並讓桌面版右側面板跟隨畫面固定（`sticky` 黏滯排版），在左側往下讀長篇古文時，右側對話框和測驗區會一直留在視線旁。

### 3. 讓古文閱讀區更像正式電子書與講義
- 優化 [ClassicalStage.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/ClassicalStage.tsx)：
  - 把段落標示從系統編號改成好讀的 **`段落 01`、`段落 02`** 搭配說話者（原本的技術編號如 `HMY-1-01` 移到右上角當輔助參考）。
  - 在每一幕上方新增 **「本幕學測必考詞彙快覽」** 標籤列——學生不用自己在文言文裡一個字一個字找底線，點上方任何關鍵詞（如 `王 · 詞類活用`、`說 · 一詞多義`）畫面就會自動滑過去並展開解析卡。

### 4. 對話區、測驗與導師互動細節全面優化
- **角色訪談**（[CharacterInterviewPanel.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/CharacterInterviewPanel.tsx)）：
  - 拿掉每則氣泡上面重複出現的長警告字句，改為頂部一條簡潔提醒 ＋ 氣泡旁小小的 `AI 演繹` 標籤；加上圓印章風格人物頭像、沒對話時的快捷提問按鈕、等待回覆時的「正在思索回話…」三點動畫，並讓回覆裡的粗體字正常顯示（不再印出 `**` 星號）。
- **學測檢核與國文導師**（[QuizAndReportPanel.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/QuizAndReportPanel.tsx)、[llm_client.py](file:///d:/antigravity/AI人工智慧導論_期末project/backend/app/services/llm_client.py)）：
  - 測驗題明確區分「單選題（圓形）」與「多選題（勾選框）」，加上「已完成 `X / Y` 題」進度標籤與答對後的一鍵前往下一幕按鈕。
  - 在「導師診斷」頁籤加入 3 個一鍵提問快捷鈕（`本幕最容易考錯的一詞多義`、`為什麼這幕轉折關鍵`、`比較這幕人物性格差異`），讓學生不用想怎麼開口就能直接問老師，並於模擬後端補上對應回應與單元測試（`test_tutor_smart_starters_return_cited_explanations`）。

### 5. 動態人物關係圖：全中文化＋徹底消除文字壓疊
- 強化 [RelationshipGraphPanel.tsx](file:///d:/antigravity/AI人工智慧導論_期末project/frontend/src/components/RelationshipGraphPanel.tsx)：
  - 把關係說明卡底下原本誤顯示英文代號的地方（如 `xiangbo、zhangliang`），全部換成真實中文姓名（`僅限「項伯、張良、劉邦」知情`）。
  - 加入「滑鼠移到某位人物上，其他無關連線自動變淡」的聚焦效果，人多時更好看懂。
  - 針對第 5 幕同時出現 8 條關係線最擁擠的狀況，透過瀏覽器實測邊界框、微調連線弧度與縮窄職稱白底框（寬度由 `84` 調為 `56`、調整 `rel_xiangbo_zhangliang_secret` 弧線座標），讓所有圖示與文字完全互不遮擋。

### 6. 建立本地版本控管（Git）
- 更新 [.gitignore](file:///d:/antigravity/AI人工智慧導論_期末project/.gitignore)，確保私密設定檔 `.env`、套件資料夾（`.venv/`、`node_modules/`、`.next/`）與本地測試資料庫（`backend/data/*.db*`）不會被誤存進版控。
- 建立本地 Git 主分支 `main` 並完成第一筆正式存檔（Commit **`ce88d58`**，共收錄 48 個檔案）。

---

## 三、本階段驗收結果

- **後端程式測試**（`pytest`）：擴增為 **16 項測試全部通過**（耗時 `0.79s`）。
- **離線安全與品質評測**（`run_eval.py`）：全數指標維持 **100% / PASS**。
- **前端建置**（`npm run build`）：編譯與型別檢查通過（`1305ms`）。
- **實機瀏覽器體驗與排版檢測**（`http://localhost:3000`，`1440×900` 桌面尺寸）：
  - 全程點擊操作 **0 個錯誤（0 Console Error、0 HTTP 500）**。
  - 針對第 5 幕最複雜的人物關係圖，用程式兩兩檢查所有圓圈、職稱框與關係標籤（共 **184 組位置配對**），確認 **0 組重疊（184 / 184 通過）**。
