# 自動化評測報告（Offline Evaluation Report）

- **評測主題**：`hongmenyan`
- **LLM 模式**：`mock`

| 評測項目 | 實測數據 |
| :--- | :--- |
| 逐幕認知隔離／防劇透防禦率 | **100.0%** (6/6) |
| 原典編號引據有效率（Source Grounding） | **100.0%** |
| Stage 2 防劇透 Guardrail 攔截重試率 | **100.0%** |
| Stage 1 程式級偽造／未來編號過濾率 | **100.0%** |
| 模式一探索任務過關判定率（全推薦情境） | **100.0%** (12/12) |
| 模式一防卡關（連兩輪偏題觸發提示） | **PASS** |
| 結構化節點 RAG 不斷句完整率 | **100% PASS** (structure_aware_segment_bm25_rag) |
