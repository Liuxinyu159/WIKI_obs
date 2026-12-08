---
name: obsidian-wiki-capture
description: >-
  Use this skill from ANY project or workspace when the user asks to save,
  archive, capture, sync, or look up knowledge, troubleshooting notes,
  architecture designs, code summaries, or documents in their personal
  Obsidian LLM Wiki knowledge base across machines.
---

# Obsidian Wiki Cross-Project Capture & Sync（跨项目知识落库与同步）

本全局技能让你在**任意电脑、任意业务项目**中使用 Antigravity 时，都能把当前会话沉淀的知识、架构设计、排错经验或文档无缝落入用户的共享 Obsidian LLM Wiki 知识库，并通过私有 Git 仓库自动同步到其他设备。

---

## 第一步：定位本机的共享知识库路径

读取本机注册文件 `~/.gemini/config/llm-wiki.json`（Windows 下为 `C:\Users\<用户名>\.gemini\config\llm-wiki.json`），获取字段：
- `vault_path`：本机 Obsidian Vault 绝对路径（例如 `C:\Users\admin\Desktop\Obisidian\database` 或远端电脑的 `D:\obsidian-wiki`）
- `machine_name`：当前电脑名称

> 若该文件不存在，提示用户在知识库目录执行一次 `.\.llm-wiki\install-global-skill.ps1` 完成注册。

---

## 第二步：区分用户意图（归档落库 vs 检索查阅）

### 场景 A：跨项目随手归档知识 / 文件到知识库（默认主流程）

1. **先同步远端最新知识库（防冲突）**
   ```powershell
   & "<vault_path>\.llm-wiki\sync.ps1" pull
   ```
   *(若尚未绑定 Git 远端，`sync.ps1` 会自动跳过拉取并只刷新本地索引，不会中断流程。)*

2. **提炼结构化原始资料（去噪、脱敏、自包含）**
   - **安全脱敏检查**：写入知识库前，务必检查并**剥离任何 API Key、密码、Token、私密凭证或敏感客户数据**。
   - 整理为一份清晰、自包含的 Markdown 文档（包含背景/问题、核心方案或关键文件要点、代码/配置片段、结论与复盘），确保脱离原项目也能看懂。

3. **写入 `raw/antigravity/`（冲突安全命名）**
   - 将整理好的内容写入临时 UTF-8 文件（或通过 `--content-file` / `--stdin`），调用：
     ```powershell
     & "<vault_path>\.llm-wiki\wiki.ps1" capture `
       --title "<简明中文或双语标题>" `
       --project "<当前工作区/项目名>" `
       --tags "<标签1,标签2>" `
       --source-files "<相关源文件路径1,路径2>" `
       --content-file "<临时markdown文件路径>"
     ```
   - `capture` 命令会自动在 `<vault_path>\raw\antigravity\` 下生成带时间戳与机器名的文件（`YYYY-MM-DD-HHmm-<machine>-<slug>.md`），写入标准 Frontmatter，并增量刷新本地混合索引。

4. **按需直接编译进 `wiki/`（推荐）**
   - 若用户明确希望“直接整理进 wiki / 生成概念页 / 归档并更新图谱”，或者内容明显具备长期复用价值：
     - 阅读 `<vault_path>\AGENTS.md` 与 `<vault_path>\wiki\index.md`；
     - 用 `& "<vault_path>\.llm-wiki\wiki.ps1" search "<核心主题>" --scope wiki` 检查已有页面；
     - 按 `wiki-ingest` 规范更新或新建 `<vault_path>\wiki\` 页面（`concepts/`、`entities/`、`topics/` 或 `qa/`），并在 Frontmatter `sources` 中引用刚生成的 `[[raw/antigravity/...]]`；
     - 同步更新 `<vault_path>\wiki\index.md` 与 `<vault_path>\wiki\log.md`；
     - 运行 `& "<vault_path>\.llm-wiki\wiki.ps1" lint` 确认零断链、零孤儿页。
   - 若用户只想快速暂存（“先扔进 raw 稍后整理”），跳过编译步骤即可（后续在任意电脑运行 `wiki-lint` 都会提醒待摄入的 `raw/antigravity/` 文件）。

5. **提交并推送到私有 Git 仓库**
   ```powershell
   & "<vault_path>\.llm-wiki\sync.ps1" push -Message "capture(<project>): <简明标题>"
   ```

6. **向用户简明汇报**
   - 告知已归档的 `raw/antigravity/` 文件路径、是否已同步编译进 `wiki/`（列出新建/更新的页面），以及 Git 推送状态。

---

### 场景 B：在其他项目中检索查阅我的 Obsidian 知识库

当用户在业务项目中问“我之前知识库里记过 XXX 吗？”或需要复用历史沉淀方案时：
1. 可选先拉取最新：`& "<vault_path>\.llm-wiki\sync.ps1" pull`
2. 执行混合检索：
   ```powershell
   & "<vault_path>\.llm-wiki\wiki.ps1" search "<查询问题或关键词>" --top-k 6 --scope all
   ```
3. 打开最相关的 `wiki/` 或 `raw/` 页面精读后，带着 `[[页面名]]` 出处回答当前项目的问题。
