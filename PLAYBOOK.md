# 复盘执行手册（PLAYBOOK）

> 源：`.workbuddy/memory/MEMORY.md` 第一至三节；由 sync.py 自动重建并同步到 git。
> 规则正文不在此处，规则全表见 `RULES.md`。

---

# 项目长期记忆：A 股每日短线复盘

## 一、版式（固定，勿改）
- 浅色皮肤。背景 `#f0f2f5`、深蓝渐变 header（meta 胶囊）、`sh-0`~`sh-6` 七段彩色 section 头、白卡片表格 + 红底表头（`border-bottom:3px solid #e63946`）、红/绿/橙/紫/灰标签、四种 alert-box（danger/warning/info/success）、`logic-grid` 左侧色条卡。母本 `work/framework_20260911.html`。
- **header 类名**：必须 `<div class="subtitle">`＋`<div class="meta">`（CSS 只定义 `.header .subtitle`／`.header .meta`／`.header .meta-item`）。勿用 header-sub／meta-grid。
- 七段结构：〇 昨日验证 → 一 题材全景 → 二 个股定位 → 三 风险澄清 → 四 逻辑框架（①②③④⑤⑥）→ 五 决策矩阵 → 六 明日清单（末尾含核心剧本＋仓位纪律）。
- 配色铁律：涨＝红 `#e63946`，跌＝绿 `#2ecc71`。比较符号写全角 ＜ ＞。灰色用内联 `style="color:#999"`（模板无 color-gray 类）。配色类只用模板已有：signal-up／signal-down／color-red／color-green。
- 闭环：上一期「六 明日清单」＝下一期「〇 昨日验证」，逐条 ✅/◐/❌，写框架级规则修正，不复述行情。跨期 ＞1 个交易日改「跨期结构验证」并声明间隔。
- spaceId `FlXz7xCeVOjiEUOZdHDKXF`；本地链条 `work/duanxian-fupan-YYYYMMDD.html`。
- 数据：`agentic_search`（domain_search）取，禁止凭记忆编造；缺失在「数据缺口说明」显式声明；口径分歧并列标注不统一。落地：本地 HTML → `import_html.py --token-stdin --file-name "短线交易复盘框架-YYYY.MM.DD（周X）.html"`（work 目录执行）→ 回协作态链接（默认不发布）。

## 二、执行定式（每日必走）
1. 查交易日（休市即结束，不生成文件、不写记忆）。
2. domain_search 3 次：①交易日+指数 ②情绪全景+连板梯队+资金+龙虎榜+两融+公告排雷 ③定点补漏（上一期清单涉及的个股/板块）。
3. 读上一期 HTML，逐条打勾。
4. python 切 `tpl_head.html`（开头到 `<body ...>` 开标签结束）+ `tpl_tail.html`（`</body>` 起）→ 正文分 4 段 Write 成 `p1~p4_YYYYMMDD.html`（各 20—25 KB）→ python 拼接 + 正则换 `<title>`。
5. 三步自检（英文串 / HTMLParser 标签闭合 / img 外链）。
6. 重取 op token → 导入（work 目录，绝对路径首参）→ `present_files` → 写记忆 → GitHub 同步（gh-pages 目录 `python sync.py`）。

### 已踩过的坑（每次必查）
- **container div**：切完必 `print(tpl_head[-80:])` 核对。head 止于 `<body>` 时 p1 开头补 `<div class="container">`；head 含 `<div class="container">` 时 p1 不补。拼接后用 `grep -c '<div\b'` 比对开闭数，不要盲目补 `</div>`（footer 后通常需再补一个闭合最外层 container）。
- **标签误闭合**：`<strong>标题：<span class="color-red">正文</strong>` 高频踩坑。正确：`<strong>标题：</strong><span class="color-red">正文</span>`。修复时别多留 `</b>`。
- **旧数据混入**：会混入上年同月同日数据。①资金/指数须核对年份；②行业资金表显示普涨而当日实为普跌则整表丢弃并声明。
- **媒体综述对表**：先拿指数点位与前一日成交额做基准对表，对不上整源剔除。
- **token**：op token 仅 1800 秒且跨会话失效，每次重取（TEMPORARY_ERROR 同 token 重试即可，NETWORK_ERROR 才重取）。
- **导入**：`--file-name` 逐条写死字面量，禁 shell 变量拼接；python 用绝对路径首参，避免 cwd 不持久。
- **能力边界**：资料库不能删节点，只能 rename 加「[废弃]」+ move 归档。`--node-block-id` 可原地更新，不产生重复节点。
- **遗留节点（需用户前端处理）**：`duanxian-fupan-20260917`（`pA9XYbj85wU57zezu9m0oY`）、旧深色版《短线复盘-2026.09.14》（`RFkS69jKAYSRaK1qFxQli9`）。
- 自动化记忆只能用 Edit 追加，禁 Write 覆盖。

## 三、定时任务
- **工作空间（2026-12-20 起）：`F:\test_proj\workbuddy`**，两个自动化的 cwds 均指向此处；旧目录 `C:\Users\LY\WorkBuddy\2026-09-14-19-55-09` 保留为只读备份，不再维护。
- 主自动化「A股每交易日短线复盘」id `eb4cbfbb-92f9-4c69-bc57-e56030cdb0a2`，工作日 17:30，cwd 项目根。
- 前置「标题更新」id `76610147-6eff-475f-8c8f-9a66fdad237a`，工作日 17:25 改主任务 name 为 `复-YYYY.MM.DD`（只传 mode/id/name）。
- 2026 休市：中秋 9/25—9/27；国庆 10/1—10/7。历史缺口 9/23、9/24、9/28—9/30、10/8、10/9 已补齐；情绪周期表 9/23—9/30 段仍为数据缺口。
