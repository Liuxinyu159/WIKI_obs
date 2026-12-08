---
name: wiki-overview
description: >-
  Use this skill when the user wants to create or update a Topic Overview /
  Map of Content (MOC) page in `wiki/topics/`, synthesize a cluster of notes
  into a structured knowledge map, or review knowledge gaps in a domain.
---

# Wiki Overview（主题综述与知识地图 SOP）

将分散在 `wiki/concepts/`、`wiki/entities/` 和 `wiki/qa/` 中的原子页面编织成体系化的主题综述页（MOC, Map of Content）。

## 执行步骤

1. **盘点主题范围**
   - 查看 `wiki/index.md`，并用混合检索收集该主题下全部相关页面：
     ```powershell
     .\.llm-wiki\wiki.ps1 search "<主题名>" --scope wiki --top-k 12
     ```

2. **设计结构化地图**
   - 参考 `templates/topic.md` 在 `wiki/topics/<主题名>.md` 创建或更新页面，建议包含：
     - **核心脉络**：用 3-5 句话讲清这个领域的整体框架。
     - **核心概念与方法**：按逻辑顺序串联 `[[concepts/...]]`。
     - **关键工具/实体/代表资料**：串联 `[[entities/...]]`。
     - **常见疑问与深度分析**：串联 `[[qa/...]]`。
     - **开放问题 / 知识盲区**：列出目前资料还不充分、值得后续补充的方向。

3. **同步索引与日志**
   - 更新 `wiki/index.md` 和 `wiki/log.md`。
   - 运行 `.\.llm-wiki\wiki.ps1 index` 与 `.\.llm-wiki\wiki.ps1 lint` 验证零断链。
