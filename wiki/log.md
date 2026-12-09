# Wiki 变更日志（Log）

> 按时间倒序记录每一次资料摄入（ingest）、问答沉淀（query）与健康巡检（lint）。

## [2026-12-09] capture & ingest | 沉淀二分查找 `l < r` 两种取整与边界更新知识点

- **来源**：[[raw/antigravity/2026-12-09-1154-DESKTOP-4VF7GT4-二分查找-l-r-的两种取整与边界更新方式]]
- **新建页面**：
  - [[二分查找]]（`wiki/concepts/二分查找.md`）
  - [[算法与数据结构]]（`wiki/topics/算法与数据结构.md`）
- **摘要**：系统整理了 `while (l < r)` 闭区间下左边界（向下取整 + `r = mid`）与右边界（向上取整 + `l = mid`）两套模板、防死循环原理及边界初始化避坑要点。

## [2026-11-28] init & seed | 初始化本地 LLM Wiki × Obsidian 框架

- **来源**：[[raw/articles/2026-11-28-llm-wiki-architecture]]
- **新建页面**：
  - [[个人知识库系统]]（`wiki/topics/个人知识库系统.md`）
  - [[LLM Wiki 范式]]（`wiki/concepts/LLM Wiki 范式.md`）
  - [[混合检索]]（`wiki/concepts/混合检索.md`）
  - [[Obsidian]]（`wiki/entities/Obsidian.md`）
- **框架配置**：初始化 `AGENTS.md`、`.agents/skills/`（4 套工作流技能）、`.llm-wiki/` 混合检索与多模型引擎、Obsidian 默认目录与图谱配色。
