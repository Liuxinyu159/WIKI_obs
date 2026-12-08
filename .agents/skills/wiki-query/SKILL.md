---
name: wiki-query
description: >-
  Use this skill when the user asks a question about their knowledge base,
  requests synthesis or comparison across notes, or wants to save a valuable
  answer back into `wiki/qa/`.
---

# Wiki Query（混合检索问答与知识回写 SOP）

结合本地混合检索（FTS5 + 向量）与 `wiki/index.md` 精准回答问题，并按需将高价值回答沉淀回知识库。

## 执行步骤

1. **多路定位上下文**
   - 先用本地混合检索查相关片段：
     ```powershell
     .\.llm-wiki\wiki.ps1 search "<用户问题核心词>" --top-k 8 --scope all
     ```
   - 如有必要，用换词或拆分子问题再检索 1-2 次，并快速浏览 `wiki/index.md` 确认是否漏掉重要主题综述页。

2. **精读关键原文**
   - 不要仅靠检索摘要作答；打开最相关的 2-5 篇 `wiki/` 页面（需要精确引用原文细节时，顺着 `sources` 打开对应的 `raw/` 原始文件）。

3. **组织有据可查的回答**
   - 回答中用 `[[页面名]]` 标明结论依据。
   - 明确区分：**知识库已有结论** vs **跨笔记综合推理** vs **知识库尚未覆盖的空白点**。

4. **可选：沉淀回写到 `wiki/qa/`**
   - 当用户要求“保存/沉淀这个回答”，或回答属于高价值跨笔记综合分析并获得用户确认时：
     - 参照 `templates/qa.md` 在 `wiki/qa/YYYY-MM-DD-简短问题.md` 创建页面，在 `sources` 中列出引用的 `wiki/` 和 `raw/` 页面。
     - 更新 `wiki/index.md`、`wiki/log.md`，并运行 `.\.llm-wiki\wiki.ps1 index`。
