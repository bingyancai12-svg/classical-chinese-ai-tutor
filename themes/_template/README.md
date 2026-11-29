# 新增文學主題包指南（Theme Pack Authoring Guide）

本系統採用宣告式主題包設計。新增一篇文學作品**不需要修改任何系統程式碼**，只需在 `themes/` 底下建立一個新資料夾（例如 `themes/chibifu/`），放入驗證通過的 `theme.json` 即可。

## 快速新增流程

1. **方式一：使用 AI 輔助草稿建置工具（推薦）**
   ```bash
   python backend/tools/author_theme.py --input your_text.txt --theme-id chibifu --title 赤壁賦 --output themes/chibifu/theme.json
   ```
   產出草稿後，請人工審校原典文字、語譯與題庫詳解，確保教材 100% 準確。

2. **方式二：手動複製範本填寫**
   複製本資料夾的 `theme.template.json` 到 `themes/<你的主題ID>/theme.json` 並依欄位填入內容。

3. **驗證主題包格式**
   ```bash
   python backend/tools/validate_theme.py themes/<你的主題ID>/theme.json
   ```

## 分層欄位說明（降門檻設計）

- **必填核心**（所有文體皆適用，如〈師說〉、〈赤壁賦〉）：
  - 基本資料（`theme_id`, `title`, `source_work`, `author`, `era`, `summary`）
  - 角色清單（`characters`）
  - 分幕內容（`acts`：每幕含原典片段 `segments`、語譯、點擊詞義 `annotations`、探索任務 `exploration_quest`、測驗 `quizzes`）
- **選填增強**（適合多方博弈作品如〈鴻門宴〉、〈燭之武退秦師〉）：
  - `commentary` / `act_commentary`：**選填**，但一旦填寫就**必須附上 `source` 權威出處**。
  - `knowledge_graph`：**選填**（`relations`、`character_known_facts`、`forbidden_spoilers`）。若省略，系統仍可完整運行，僅不顯示動態人物關係圖。
