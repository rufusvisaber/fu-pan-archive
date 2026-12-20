# GitHub Pages 复盘归档 · 一次性设置

站点内容已全部准备就绪（46 篇复盘 + 列表页 + 自动同步脚本），只差在浏览器里创建仓库并首次推送。

## 你需要做的（约 2 分钟）

### 1. 创建仓库

打开 <https://github.com/new>，按如下填写：

- **Repository name**：`fu-pan-archive`
- **Description**（可选）：A 股短线交易复盘归档
- **Public / Private**：选 **Public**（Free 账户私有仓库无法启用 Pages；即使选私有，Pages 内容也会被公开访问）
- **Initialize this repository with**：**全部不要勾选**（不要加 README、.gitignore、license）
- 点击 **Create repository**

### 2. 回来告诉我

创建完成后，回来发一句「仓库建好了」，我会自动执行首次推送和 Pages 配置检查。

（首次推送时 Git Credential Manager 会弹出 GitHub 登录窗口，在浏览器里完成登录授权即可，之后会记住凭据、每天自动推送无需再登录。）

## 完成后的使用方式

- **站点地址**：<https://rufusvisaber.github.io/fu-pan-archive/>
- **规则全表**：<https://rufusvisaber.github.io/fu-pan-archive/rules.html>（首页顶部的「复盘框架累积规则全表」入口可直接进入；原始 Markdown 见 `RULES.md`）。
- **知识库导航**（首页顶部统一导航）：时序数据 `data.html`、元发现 `findings.html`、日志索引 `journal.html`、执行手册 `playbook.html`。
- 列表页按年月分组、日期倒序，支持搜索和年份筛选，点击任意一条打开当天完整复盘。
- 唯一权威规则源文件是 `../.workbuddy/memory/RULES.md`；`sync.py` 每次运行把它字节级复制为仓库内的 `RULES.md`（每次追加都进 git 历史），并重建 `rules.html` 可检索规则页（编号/关键词搜索、正倒序切换、关联规则互跳）。
- 其余知识库产物也全部由 `sync.py` 自动重建：`sentiment.csv` + `data.html`（62 期复盘第 ④ 节滚动表格合并去重为 70 期时序）、`findings.md/html`（元发现时间线）、`rules-index.json`（规则引用网络）、`notes/`（当日日志全文 + 可读页）、`RUNLOG.md`（执行记忆）、`nodes.json`（资料库节点映射）、`PLAYBOOK.md`（执行手册）、`templates/`（版式母本）。`.nojekyll` 保证 Pages 按静态文件直接提供。
- 每个交易日 17:30 的复盘任务生成 HTML 后，会自动复制进归档、重建列表页与规则页并推送更新，无需手动操作。
- 手动同步：`cd gh-pages && python sync.py`（`--no-push` 只更新本地文件）
- **凭据**：已通过 Git Credential Manager 持久保存到本机，每天自动推送不会再弹授权窗口。只有 token 过期或手动清除凭据时才需要重新登录一次。

## 目录说明

```
gh-pages/
├── index.html          # 列表页 + 知识库导航（脚本自动生成）
├── rules.html          # 规则全表可检索页
├── RULES.md            # 唯一权威规则源副本（进 git 历史）
├── data.html           # 情绪周期时序图表页
├── sentiment.csv       # 70 期时序数据
├── findings.md/html    # 元发现时间线（33 条）
├── rules-index.json    # 规则引用网络（350 节点 / 230 引用）
├── journal.html        # 日志索引
├── notes/              # 57 篇当日日志（.md 源 + .html 可读页）
├── RUNLOG.md           # 52 次自动化执行记忆
├── nodes.json          # 52 个资料库节点映射
├── PLAYBOOK.md/html    # 执行手册
├── templates/          # 版式母本 tpl_head / tpl_tail
├── posts/              # 62 篇复盘 HTML
├── sync.py             # 同步脚本（以上产物全部自动重建）
├── .nojekyll / .gitignore
└── SETUP.md            # 本说明
```

工作空间根目录：`F:\test_proj\workbuddy`（含 `.workbuddy/memory/`、`work/`、`gh-pages/`）。
