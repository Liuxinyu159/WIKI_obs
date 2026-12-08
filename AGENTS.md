# LLM Wiki × Obsidian 知识库 Agent 规范

本仓库是一套基于 **Obsidian + 编译型 LLM Wiki + 本地混合检索** 的个人知识库。你作为本知识库的维护与研究 Agent，负责在人类用户的指导下持续编译、联结、检索和巡检知识库。

---

## 1. 铁律（Invariant Rules）

1. **`raw/` 严格只读**：`raw/` 下的文件是人类投喂的原始资料（文章、论文、剪藏、手写速记）。**绝对不要修改、删减或重写 `raw/` 中的内容**（除非用户明确要求整理或重命名）。
2. **`wiki/` 由你持续编译与维护**：所有提炼后的知识页存放在 `wiki/` 中，并严格遵守 Frontmatter 与 Obsidian 双向链接规范。
3. **每次修改 `wiki/` 必须同步三件事**：
   - 更新 `wiki/index.md`（新增/修改条目及一句话摘要）
   - 追加一条时间戳记录到 `wiki/log.md`
   - 运行本地索引刷新命令：`.\.llm-wiki\wiki.ps1 index`
4. **严格基于来源，标注不确定性**：所有事实性结论必须用 `[[raw/...]]` 或 `[[页面名]]` 标明来源；发现多份资料观点冲突时，在正文中显式标注分歧并列出双方出处，不要偷偷抹平矛盾。
5. **保持链接干净，杜绝孤儿页**：新建任何 `wiki/` 页面时，至少从 1 个相关页面（概念页、实体页或 `wiki/topics/` 综述页）链入它，避免它成为图谱中的孤岛。

---

## 2. 目录契约

| 目录 / 文件 | 角色 | 写入权限 |
| :--- | :--- | :--- |
| `raw/articles/`、`raw/papers/`、`raw/notes/`、`raw/antigravity/` | 原始资料源（含跨设备 Antigravity 归档） | 只读（`capture` 仅追加新文件） |
| `wiki/index.md` | 全库总目录（按类型分组 + 一句话摘要） | Agent 维护 |
| `wiki/log.md` | 按时间倒序的变更日志 | Agent 追加 |
| `wiki/concepts/` | 核心概念、方法论、原理页 | Agent 维护 |
| `wiki/entities/` | 工具、框架、人物、公司、书籍、论文页 | Agent 维护 |
| `wiki/topics/` | 主题综述 / 知识地图（MOC） | Agent 维护 |
| `wiki/qa/` | 高价值问答与深度分析沉淀 | Agent 按需写入 |
| `templates/` | Obsidian 笔记模板 | 只读参考 |
| `.llm-wiki/` | 本地混合检索引擎、多设备 Git 同步脚本与全局技能安装器 | 仅按需运行 CLI |

---

## 3. Wiki 页面标准格式

除 `wiki/index.md` 和 `wiki/log.md` 外，每篇 `wiki/` 页面必须包含规范 YAML Frontmatter：

```markdown
---
title: 页面标题（与文件名一致）
type: concept | entity | topic | qa
tags:
  - 主题标签
sources:
  - "[[raw/articles/原始文件名]]"
updated: YYYY-MM-DD
---
```

写作风格要求：
- 默认使用简体中文，专业术语首次出现可保留英文（如 `混合检索（Hybrid Search）`）。
- 优先使用 Obsidian 最短路径双向链接 `[[页面名]]`，不使用 Markdown 相对路径链接。
- 概念页/实体页保持原子化与高密度；当多个概念形成体系时，聚合到 `wiki/topics/` 下的主题综述页。

---

## 4. 本地混合检索、跨项目归档与多设备同步工具

所有命令在仓库根目录通过 PowerShell 运行（自动调用 `uv` 的 Python 3.12 环境，无需手动配置）：

- **增量构建/更新索引**：`.\.llm-wiki\wiki.ps1 index`（加 `--full` 强制全量重建）
- **混合检索（FTS5 BM25 + 向量 RRF）**：`.\.llm-wiki\wiki.ps1 search "<关键词或问题>" --top-k 8 --scope all`
  - 可用参数：`--scope wiki|raw|all`、`--mode hybrid|fts|vector`、`--json`
- **跨项目知识归档**：`.\.llm-wiki\wiki.ps1 capture --title "<标题>" --project "<项目名>" --content-file "<文件>"`
- **健康巡检（断链/孤儿/漏登记/待摄入 raw/）**：`.\.llm-wiki\wiki.ps1 lint`
- **统计概览**：`.\.llm-wiki\wiki.ps1 stats`
- **环境与模型诊断**：`.\.llm-wiki\wiki.ps1 doctor`
- **多设备 Git 同步**：`.\.llm-wiki\sync.ps1 pull` / `.\.llm-wiki\sync.ps1 push -Message "..."` / `.\.llm-wiki\sync.ps1 status`

---

## 5. 工作流技能（Skills）

遇到以下典型任务时，请激活 `.agents/skills/` 下对应的专项 Skill 执行完整 SOP：

- **摄入新资料 / 编译 `raw/`**：使用 `wiki-ingest`（`.agents/skills/wiki-ingest/SKILL.md`）
- **基于知识库深度问答 / 沉淀 `wiki/qa/`**：使用 `wiki-query`（`.agents/skills/wiki-query/SKILL.md`）
- **知识库巡检与修复**：使用 `wiki-lint`（`.agents/skills/wiki-lint/SKILL.md`）
- **生成或重构主题综述（MOC）**：使用 `wiki-overview`（`.agents/skills/wiki-overview/SKILL.md`）
