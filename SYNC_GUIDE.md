# 多设备同步与跨项目 Antigravity 知识落库指南

这套方案以 **私有 Git 仓库（GitHub / Gitee / GitLab）** 作为跨设备单一事实源，配合 **Antigravity 全局技能（`obsidian-wiki-capture`）**，实现：
1. **多台 Windows 电脑实时共享同一套 Obsidian + LLM Wiki**（本地混合索引 `.llm-wiki/index.db` 不走网络传输，各机增量秒级重建，零二进制冲突）。
2. **在远端另一台电脑的任意业务项目里使用 Antigravity 时**，一句话即可将文档、架构设计、排错经验自动脱敏归档到 `raw/antigravity/`、可选编译进 `wiki/` 并推送回共享仓库。

---

## 一、在当前电脑（电脑 A）绑定私有 Git 仓库（只需做一次）

1. 在 **GitHub / Gitee / GitLab** 新建一个**私有（Private）空仓库**（不要勾选自动创建 README / .gitignore），复制仓库地址（HTTPS 或 SSH 均可）。
2. 如果本机尚未设置过 Git 用户名和邮箱，先在 PowerShell 运行：
   ```powershell
   git config --global user.name "你的名字"
   git config --global user.email "你的邮箱@example.com"
   ```
3. 在本仓库根目录执行一键初始化并推送：
   ```powershell
   .\.llm-wiki\sync.ps1 init-remote -Url "https://github.com/你的账号/你的私有仓库.git"
   ```
4. 本机已经为你安装好了 Antigravity 全局技能（如需重装或迁移目录后重新绑定，运行 `.\.llm-wiki\install-global-skill.ps1` 即可）。

---

## 二、在远端另一台 Windows 电脑（电脑 B）接入（仅需 2 步）

1. 将私有仓库克隆到远端电脑的任意路径（路径不需要和电脑 A 一致，例如 `D:\obsidian-wiki`）：
   ```powershell
   git clone https://github.com/你的账号/你的私有仓库.git D:\obsidian-wiki
   cd D:\obsidian-wiki
   ```
2. 运行一键安装器，把这台电脑的仓库路径注册到 Antigravity 全局技能，并初始化本地混合检索索引：
   ```powershell
   .\.llm-wiki\install-global-skill.ps1
   .\.llm-wiki\wiki.ps1 index
   ```

> **提示**：远端电脑 B 只需要安装了 `git` 以及 `uv`（或 Python 3.11+），甚至**不需要安装 Obsidian 软件**，就能让 Antigravity 正常归档、编译、检索和同步知识库！

---

## 三、日常跨设备使用方式

### 1. 在任意电脑、任意项目中用 Antigravity 随手归档
打开任意业务代码项目（无需切到 Obsidian 目录），直接对 Antigravity 说：
- *“把刚才排查这个 Bug 的根因和解决方案归档到我的 Obsidian 知识库，并编译进 wiki”*
- *“把这份架构设计文档摘要保存到知识库并推送同步”*
- *“去我的 Obsidian 知识库查一下之前整理的 XXX 方案”*

Antigravity 会自动触发全局技能 `obsidian-wiki-capture`：
1. `sync.ps1 pull` 拉取远端最新内容；
2. 脱敏并写入 `raw/antigravity/YYYY-MM-DD-HHmm-<机器名>-<主题>.md`（带来源机器、来源项目和源文件列表）；
3. （按需）编译更新 `wiki/`、`index.md`、`log.md`；
4. 刷新本地检索索引并 `sync.ps1 push` 推回私有 Git 仓库。

### 2. 在主电脑的 Obsidian 中自动看到远端新知识
- **命令行方式**：随时运行 `.\.llm-wiki\sync.ps1 pull`（拉取远端新知识 + 自动刷新本机混合检索索引）。
- **Obsidian 内自动拉取（推荐）**：在 Obsidian 设置 → 第三方插件 → 社区插件市场中搜索安装 **Git**（原 Obsidian Git），开启「启动时自动拉取（Pull on startup）」和定时拉取（例如每 10 分钟），之后打开 Obsidian 就能直接看到远端电脑推送过来的最新笔记和彩色图谱！

---

## 四、同步命令速查

```powershell
# 查看 Git 同步状态与未提交变更
.\.llm-wiki\sync.ps1 status

# 拉取远端最新知识 + 增量重建本机检索索引
.\.llm-wiki\sync.ps1 pull

# 增量重建索引 + 提交本地更改 + rebase 并推送到远端
.\.llm-wiki\sync.ps1 push -Message "docs: 更新知识库"
```
