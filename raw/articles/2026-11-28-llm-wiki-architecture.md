---
title: "本地 LLM Wiki 与 Obsidian 结合的知识库架构笔记"
type: raw
source_url: "local-seed"
captured: 2026-11-28
tags:
  - llm-wiki
  - obsidian
  - pkm
---

# 本地 LLM Wiki 与 Obsidian 结合的知识库架构笔记

传统个人知识库面临两大痛点：一是纯人工在 Obsidian 里整理笔记成本太高，资料越囤越多最终变成“只存不看”的垃圾场；二是纯 RAG（检索增强生成）方案每次提问都在零散原始文档里临时切片拼凑，缺乏跨文档的持续提炼、概念沉淀与观点演化。

**LLM Wiki 范式**提出了一种不同的思路：把大语言模型当成持续工作的“知识库编译员与编辑”，而不是一次性的问答检索器。

1. **原始资料层（`raw/`）**：由人类只读投喂文章、论文、剪藏和碎片笔记，保证事实源头不可篡改。
2. **编译知识层（`wiki/`）**：由 LLM 读取新资料后，持续更新概念页、实体页和主题综述页，显式维护 Obsidian 的双向链接、总目录 `index.md` 和变更日志 `log.md`。
3. **混合检索层（Hybrid Search）**：当知识库规模增长到数百上千篇时，仅靠模型遍历目录上下文不够高效。在本地使用 SQLite FTS5（关键词 BM25，支持中文分词）结合向量相似度（Embedding），通过倒数排名融合（RRF）实现高精度召回，既能精准命中专有名词，也能理解语义相近的提问。
4. **人类与工具的分工**：Obsidian 作为纯本地 Markdown 的阅读器、编辑器和知识图谱视图；AI Coding Agent 通过 `AGENTS.md` 和专项 Skills 执行摄入（Ingest）、问答回写（Query）与健康巡检（Lint）。
