---
name: wiki-lint
description: >-
  Use this skill when the user asks to audit, lint, health-check, clean up,
  fix broken links, find orphan notes, detect contradictions, or check index
  consistency in the Obsidian knowledge base.
---

# Wiki Lint（知识库健康巡检与修复 SOP）

对知识库执行“结构检查 + 语义审查”双重巡检，保持图谱健康与知识一致。

## 执行步骤

1. **运行自动化结构巡检**
   ```powershell
   .\.llm-wiki\wiki.ps1 stats
   .\.llm-wiki\wiki.ps1 lint
   ```

2. **逐项检查并分类问题**
   - **断链（Broken Wikilinks）**：判断是拼写错误、页面重命名残留，还是值得新建的“概念占位页”。
   - **孤儿页面（Orphan Wiki Pages）**：检查应该被哪个 `wiki/topics/` 综述页或相关概念页链入。
   - **Frontmatter 缺失**：补齐 `title`、`type`、`tags`、`sources`、`updated`。
   - **`index.md` 漂移**：将漏登记的页面补回 `wiki/index.md`，移除已不存在的条目。
   - **待摄入的 `raw/`**：向用户列出尚未消化的原始文件，询问是否顺手执行 `wiki-ingest`。
   - **语义层审查（按需抽查或针对指定主题）**：检查多个页面之间是否存在概念重复、术语不统一、或陈旧/冲突观点。

3. **先汇报，或按用户指令直接修复**
   - 纯技术性问题（同步 `index.md`、补齐缺失 Frontmatter、刷新 `index.db`）可直接修复并汇报。
   - 涉及合并页面、删改观点或裁决冲突的改动，先列出建议清单请用户确认后再执行。

4. **收尾验证**
   - 修复完成后在 `wiki/log.md` 追加一条 `lint` 记录，并重新运行：
     ```powershell
     .\.llm-wiki\wiki.ps1 index
     .\.llm-wiki\wiki.ps1 lint
     ```
   - 确保检查项清零或只剩用户明确延后的项目。
