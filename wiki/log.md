# Wiki 变更日志（Log）

> 按时间倒序记录每一次资料摄入（ingest）、问答沉淀（query）与健康巡检（lint）。

## [2026-12-10] capture & ingest | 沉淀 SDK 原理、内联 SDK、iframe 协作与工程避坑指南

- **来源**：
  - [[raw/antigravity/2026-12-10-1748-DESKTOP-4VF7GT4-SDK在开发项目中的核心原理与常见使用点]]
- **新建页面**：
  - [[前端与软件工程架构]]（`wiki/topics/前端与软件工程架构.md`）
  - [[SDK 原理与工程实践]]（`wiki/concepts/SDK 原理与工程实践.md`）
- **摘要**：系统梳理广义 SDK 与 Web 前端 SDK 的定位区别、前端常规 SDK 与平台内联 SDK（Snippet 队列 / Bridge 通信桥）的运行逻辑、SDK 与 `iframe` 嵌入的协作模式、6 大适用场景与 3 类反例，以及使用方/开发方双视角的工程避坑清单。

## [2026-12-10] capture & ingest | 沉淀 Java 单源/多源 BFS 模板与刷题语法避坑

- **来源**：
  - [[raw/antigravity/2026-12-10-1053-DESKTOP-4VF7GT4-Java-单源BFS与多源BFS-解题思路模板与高频陷阱]]
  - [[raw/antigravity/2026-12-10-1053-DESKTOP-4VF7GT4-Java刷题语法避坑-String增强for与List遍历删除]]
- **新建页面**：
  - [[广度优先搜索]]（`wiki/concepts/广度优先搜索.md`）
  - [[Java刷题常见语法陷阱]]（`wiki/concepts/Java刷题常见语法陷阱.md`）
- **更新页面**：
  - [[算法与数据结构]]（`wiki/topics/算法与数据结构.md`）
- **摘要**：整理 Java 版单源 BFS、多源 BFS 与多次单源 BFS 模板及 6 大高频陷阱，并汇总 `for (char ch : str)` 编译报错与 `List` 遍历删除元素的报错原因及 5 种安全写法。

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
