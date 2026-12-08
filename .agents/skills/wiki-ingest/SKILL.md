---
name: wiki-ingest
description: >-
  Use this skill when the user adds new raw materials (articles, papers, notes,
  clippings) to `raw/` or asks to ingest, digest, compile, or absorb materials
  into the Obsidian `wiki/`.
---

# Wiki Ingest（资料摄入与编译 SOP）

将 `raw/` 中的原始资料消化、拆解、融合进 `wiki/`，并维护双向链接、总目录、日志与本地混合检索索引。

## 执行步骤

1. **定位待摄入资料**
   - 如果用户指定了文件或粘贴了原文（若粘贴了原文，先徵得同意或按分类保存到 `raw/articles/`、`raw/papers/` 或 `raw/notes/`，文件名格式 `YYYY-MM-DD-简短主题.md`）。
   - 如果用户说“摄入所有新资料”，先运行：
     ```powershell
     .\.llm-wiki\wiki.ps1 lint
     ```
     查看「待摄入编译的 raw/ 原始资料」清单。

2. **阅读原文并探测已有知识**
   - 完整阅读目标 `raw/` 文件。
   - 阅读 `wiki/index.md`，并针对核心主题运行 1-3 次混合检索，找出已存在的相关页面，避免重复造页：
     ```powershell
     .\.llm-wiki\wiki.ps1 search "<核心主题>" --scope wiki --top-k 8
     ```

3. **规划变更（优先更新旧页，克制新建页面）**
   - **更新现有页面**：如果某概念/实体页已存在，将新观点、数据、案例合并进去，在 Frontmatter 的 `sources` 中追加该 `raw/` 路径，并更新 `updated` 日期。如与原有内容存在冲突，显式增加「争议/不同视角」小节并标明双方出处。
   - **新建页面**：仅当某概念、实体或主题足够独立且值得长期复用时新建页面（套用 `templates/` 中对应模板放入 `wiki/concepts/`、`wiki/entities/` 或 `wiki/topics/`）。
   - **双向联结**：确保新建页面至少与 1-2 个已有页面互链（既向外链，也被至少一个主题页或相关页链入）。

4. **同步导航与日志**
   - 更新 `wiki/index.md`：按分类补齐新条目或修订摘要。
   - 在 `wiki/log.md` 顶部（最新在最前）追加本次摄入记录，列出源文件和所有新建/修改的 `wiki/` 页面。

5. **刷新索引与校验**
   - 运行增量索引和健康检查：
     ```powershell
     .\.llm-wiki\wiki.ps1 index
     .\.llm-wiki\wiki.ps1 lint
     ```
   - 确认没有引入新的断链、孤儿页或缺失 Frontmatter。

6. **向用户汇报**
   - 简明列出：吸收了哪几份原始资料、新建了哪些页面、更新了哪些页面、发现了哪些值得关注的知识关联或冲突。
