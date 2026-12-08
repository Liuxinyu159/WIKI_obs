# 本地 LLM Wiki × Obsidian 个人知识库

欢迎使用你的本地 **LLM Wiki + Obsidian + 混合检索** 知识库框架！

## 一、日常怎么用（3 步闭环）

1. **投喂资料（你来做）**
   - 把网页剪藏、文章、论文笔记、随手想法放进 `raw/`（`articles/`、`papers/`、`notes/`）。
   - 在 Obsidian 中按 `Ctrl+N` 新建的速记默认会自动保存到 `raw/notes/`。
2. **让 AI Agent 编译与问答（核心入口）**
   - 直接用 Antigravity / Claude Code 打开本目录，像聊天一样下达指令：
     - `把 raw/ 里的新资料摄入编译进 wiki`（自动触发 `wiki-ingest` 技能）
     - `结合知识库回答：xxx，如果值得留存请沉淀到 wiki/qa`（自动触发 `wiki-query` 技能）
     - `帮我做一次知识库健康巡检并修复问题`（自动触发 `wiki-lint` 技能）
     - `帮我整理一份关于 xxx 的主题综述页`（自动触发 `wiki-overview` 技能）
3. **在 Obsidian 里阅读与探索**
   - 日常主要阅读 `wiki/`（从 `wiki/index.md` 或 `wiki/topics/` 入口进入）。
   - 按 `Ctrl+G` 打开**关系图谱（Graph View）**，已为你预设分组配色：
     - 金色：主题综述（`wiki/topics/`）
     - 蓝色：核心概念（`wiki/concepts/`）
     - 绿色：工具与实体（`wiki/entities/`）
     - 紫色：问答沉淀（`wiki/qa/`）
     - 灰色：原始资料（`raw/`）

---

## 二、切换本地模型 / 云端 API

所有模型后端都在 [`.llm-wiki/config.toml`](./.llm-wiki/config.toml) 中统一配置：

- **默认状态（零配置开箱即用）**：`embedding.provider = "local"`，完全离线、零依赖，结合 SQLite FTS5 中文分词即可进行混合检索。
- **接入本地 Ollama（推荐离线进阶）**：
  1. 安装 Ollama 后拉取向量模型：`ollama pull bge-m3`（及对话模型如 `ollama pull qwen2.5:14b`）。
  2. 将 `.llm-wiki/config.toml` 中 `[embedding]` 的 `provider` 改为 `"ollama"`。
  3. 运行 `.\.llm-wiki\wiki.ps1 index --full` 重建向量索引。
- **接入云端 API（OpenAI / DeepSeek / SiliconFlow / Gemini / Claude）**：
  1. 复制 `.llm-wiki/.env.example` 为 `.llm-wiki/.env` 并填入对应 API Key。
  2. 在 `.llm-wiki/config.toml` 修改 `[embedding].provider` 或 `[llm].provider` 及对应 `base_url` / `model`。
  3. 运行 `.\.llm-wiki\wiki.ps1 doctor` 检查连通性，再运行 `.\.llm-wiki\wiki.ps1 index --full`。

---

## 三、常用命令行速查

在仓库根目录 PowerShell 下运行：

```powershell
# 查看知识库与索引统计
.\.llm-wiki\wiki.ps1 stats

# 增量更新混合检索索引（切换 Embedding 模型后加 --full）
.\.llm-wiki\wiki.ps1 index

# 本地混合检索（FTS5 + 向量 RRF）
.\.llm-wiki\wiki.ps1 search "混合检索" --top-k 6

# 健康巡检（断链、孤儿页、漏登记、待摄入 raw/）
.\.llm-wiki\wiki.ps1 lint

# 使用 config.toml 中配置的 LLM 直接命令行问答（加 --save 可沉淀到 wiki/qa/）
.\.llm-wiki\wiki.ps1 ask "LLM Wiki 和传统 RAG 有什么区别？"

# 环境与模型配置自检
.\.llm-wiki\wiki.ps1 doctor

# 多设备 Git 同步（详见 SYNC_GUIDE.md）
.\.llm-wiki\sync.ps1 status
.\.llm-wiki\sync.ps1 pull
.\.llm-wiki\sync.ps1 push -Message "docs: sync wiki"
```

---

## 四、多设备同步 & 远端电脑 Antigravity 知识落库

完整配置步骤见 [SYNC_GUIDE.md](./SYNC_GUIDE.md)：
- 在当前电脑运行 `.\.llm-wiki\sync.ps1 init-remote -Url "<私有Git仓库地址>"` 绑定云端私有仓库。
- 在远端 Windows 电脑 `git clone` 后运行 `.\.llm-wiki\install-global-skill.ps1`，即可在**任意业务项目**中用 Antigravity 一句话将知识/文档归档、编译并同步回本知识库。
