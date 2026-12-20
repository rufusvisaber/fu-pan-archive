#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
短线复盘 GitHub Pages 同步脚本
用法：
  python sync.py            # 复制复盘 + 同步规则全表 + 重建列表页/规则页 + git 提交推送
  python sync.py --no-push  # 只更新本地文件，不推送

规则全表以 ../.workbuddy/memory/RULES.md 为唯一权威源：
每次运行复制为本站 RULES.md（进 git 历史），并生成 rules.html 供首页访问。
"""
import html
import os
import re
import sys
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / "work"
POSTS = HERE / "posts"
INDEX = HERE / "index.html"
RULES_SRC = HERE.parent / ".workbuddy" / "memory" / "RULES.md"
RULES_DST = HERE / "RULES.md"
RULES_PAGE = HERE / "rules.html"
PATTERN = re.compile(r"^duanxian-fupan-(\d{8})\.html$")
RULE_LINE = re.compile(r"^(?:(\d+)\.\s+)?\*\*(.+?)\*\*(.*)$")
RULE_NUM = re.compile(r"^(\d+)（")
RULE_DATE = re.compile(r"（(\d{1,2}/\d{1,2})")
WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]

PUSH = "--no-push" not in sys.argv


def extract_meta(path):
    """从复盘 HTML 提取 title 与 subtitle"""
    html = path.read_text(encoding="utf-8", errors="ignore")
    title_m = re.search(r"<title>(.*?)</title>", html, re.S)
    sub_m = re.search(r'<div class="subtitle">(.*?)</div>', html, re.S)
    title = title_m.group(1).strip() if title_m else "短线交易复盘"
    subtitle = ""
    if sub_m:
        subtitle = re.sub(r"<[^>]+>", "", sub_m.group(1))
        subtitle = re.sub(r"\s+", " ", subtitle).strip()
    return title, subtitle


def copy_posts():
    copied = []
    for src in sorted(WORK.glob("duanxian-fupan-*.html")):
        m = PATTERN.match(src.name)
        if not m:
            continue
        dst = POSTS / src.name
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dst)
        copied.append((m.group(1), dst))
    return copied


def build_index(entries, rule_count=0):
    """entries: list of (date_str, path)；rule_count 用于首页规则入口的条数展示"""
    items = []
    for date_str, path in entries:
        try:
            dt = datetime.strptime(date_str, "%Y%m%d")
        except ValueError:
            continue
        title, subtitle = extract_meta(path)
        items.append({
            "date": date_str,
            "dt": dt,
            "weekday": WEEKDAYS[dt.weekday()],
            "ym": dt.strftime("%Y 年 %m 月"),
            "display": dt.strftime("%m.%d"),
            "year": dt.strftime("%Y"),
            "title": title,
            "subtitle": subtitle,
            "href": "posts/" + path.name,
        })
    items.sort(key=lambda x: x["date"], reverse=True)

    groups = {}
    for it in items:
        groups.setdefault(it["ym"], []).append(it)

    total = len(items)
    first = items[-1]["display"] if items else "-"
    last = items[0]["display"] if items else "-"
    latest = items[0] if items else None

    group_html = []
    for ym, rows in groups.items():
        cards = []
        for r in rows:
            is_latest = latest and r["date"] == latest["date"]
            badge = '<span class="tag tag-danger">最新</span>' if is_latest else ""
            sub = r["subtitle"] or "A 股短线复盘"
            if len(sub) > 90:
                sub = sub[:90] + "…"
            cards.append(f'''      <a class="card" href="{r['href']}" target="_blank" rel="noopener">
        <div class="card-date">
          <span class="day">{r['display']}</span>
          <span class="week">周{r['weekday']}</span>
        </div>
        <div class="card-body">
          <div class="card-title">{r['title']} {badge}</div>
          <div class="card-sub">{sub}</div>
        </div>
        <div class="card-arrow">→</div>
      </a>''')
        group_html.append(f'''    <section class="group">
      <h2 class="group-title"><span class="group-dot"></span>{ym}<span class="group-count">{len(rows)} 篇</span></h2>
      <div class="cards">
{chr(10).join(cards)}
      </div>
    </section>''')

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>短线交易复盘 · 归档</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: -apple-system, "Microsoft YaHei", "PingFang SC", sans-serif;
    background: #f0f2f5; color: #1a1a2e; line-height: 1.6; padding-bottom: 60px;
  }}
  .container {{ max-width: 1100px; margin: 0 auto; padding: 0 20px; }}
  .header {{
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    color: #fff; padding: 40px 36px; border-radius: 0 0 20px 20px;
    position: relative; overflow: hidden;
  }}
  .header::after {{
    content: ''; position: absolute; top: 0; right: 0; width: 320px; height: 100%;
    background: linear-gradient(90deg, transparent, rgba(230,57,70,0.18));
  }}
  .header h1 {{ font-size: 30px; font-weight: 800; letter-spacing: 1px; position: relative; z-index: 1; }}
  .header .subtitle {{ font-size: 14px; color: #a0aec0; margin-top: 8px; position: relative; z-index: 1; }}
  .header .meta {{ display: flex; gap: 10px; margin-top: 18px; flex-wrap: wrap; position: relative; z-index: 1; }}
  .meta-item {{
    background: rgba(255,255,255,0.08); padding: 6px 16px; border-radius: 20px;
    font-size: 13px; color: #cbd5e0;
  }}
  .meta-item span {{ color: #e63946; font-weight: 700; }}

  .rules-banner {{
    background: #fff; margin-top: 24px; padding: 18px 20px; border-radius: 12px;
    box-shadow: 0 2px 12px rgba(0,0,0,0.06); display: flex; align-items: center; gap: 18px;
    text-decoration: none; color: inherit; border-left: 4px solid #e63946;
    transition: transform .15s, box-shadow .15s;
  }}
  .rules-banner:hover {{ transform: translateX(4px); box-shadow: 0 4px 18px rgba(230,57,70,0.15); }}
  .rb-icon {{
    min-width: 46px; height: 46px; border-radius: 10px; background: #e63946; color: #fff;
    font-size: 20px; font-weight: 800; display: flex; align-items: center; justify-content: center;
  }}
  .rb-body {{ flex: 1; min-width: 0; }}
  .rb-title {{ font-size: 16px; font-weight: 700; color: #1a1a2e; margin-bottom: 3px; }}
  .rb-sub {{ font-size: 12px; color: #718096; }}

  .toolbar {{
    background: #fff; margin: 12px 0 8px; padding: 16px 20px; border-radius: 12px;
    box-shadow: 0 2px 12px rgba(0,0,0,0.06); display: flex; gap: 14px;
    align-items: center; flex-wrap: wrap;
  }}
  .search {{
    flex: 1; min-width: 240px; padding: 10px 16px; border: 2px solid #eef0f3;
    border-radius: 10px; font-size: 14px; outline: none; transition: border-color .2s;
  }}
  .search:focus {{ border-color: #e63946; }}
  .filter-btns {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .filter-btn {{
    padding: 8px 16px; border: 1.5px solid #e2e8f0; border-radius: 8px;
    background: #fff; color: #4a5568; font-size: 13px; cursor: pointer;
    font-weight: 600; transition: all .2s;
  }}
  .filter-btn:hover {{ border-color: #e63946; color: #e63946; }}
  .filter-btn.active {{ background: #e63946; color: #fff; border-color: #e63946; }}

  .group {{ margin-top: 28px; }}
  .group-title {{
    font-size: 17px; font-weight: 700; color: #2c3e50; margin-bottom: 12px;
    display: flex; align-items: center; gap: 10px;
  }}
  .group-dot {{ width: 6px; height: 20px; background: #e63946; border-radius: 3px; }}
  .group-count {{ font-size: 12px; color: #999; font-weight: 400; margin-left: 6px; }}
  .cards {{ display: flex; flex-direction: column; gap: 10px; }}

  .card {{
    background: #fff; border-radius: 12px; padding: 16px 20px;
    display: flex; align-items: center; gap: 18px; text-decoration: none;
    color: inherit; box-shadow: 0 2px 12px rgba(0,0,0,0.05);
    border-left: 4px solid #e63946; transition: transform .15s, box-shadow .15s;
  }}
  .card:hover {{ transform: translateX(4px); box-shadow: 0 4px 18px rgba(230,57,70,0.15); }}
  .card-date {{ min-width: 76px; text-align: center; }}
  .card-date .day {{ display: block; font-size: 20px; font-weight: 800; color: #1a1a2e; }}
  .card-date .week {{ display: block; font-size: 12px; color: #999; margin-top: 2px; }}
  .card-body {{ flex: 1; min-width: 0; }}
  .card-title {{ font-size: 15px; font-weight: 700; color: #1a1a2e; margin-bottom: 4px; }}
  .card-sub {{
    font-size: 12px; color: #718096;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }}
  .card-arrow {{ font-size: 22px; color: #e63946; font-weight: 700; }}
  .tag {{
    display: inline-block; padding: 1px 8px; border-radius: 8px; font-size: 11px;
    font-weight: 600; vertical-align: middle;
  }}
  .tag-danger {{ background: #c0392b; color: #fff; }}

  .empty {{ text-align: center; padding: 60px 20px; color: #999; display: none; }}
  .footer {{ text-align: center; color: #a0aec0; font-size: 12px; margin-top: 40px; }}

  @media (max-width: 640px) {{
    .header {{ padding: 28px 22px; border-radius: 0 0 16px 16px; }}
    .header h1 {{ font-size: 23px; }}
    .card {{ padding: 14px; gap: 12px; }}
    .card-date {{ min-width: 58px; }}
    .card-date .day {{ font-size: 17px; }}
    .card-sub {{ white-space: normal; }}
  }}
</style>
</head>
<body>
  <div class="header">
    <div class="container" style="padding:0">
      <h1>短线交易复盘 · 归档</h1>
      <div class="subtitle">每日复盘按日期归档，点击任意一条查看完整内容</div>
      <div class="meta">
        <div class="meta-item">共 <span>{total}</span> 篇</div>
        <div class="meta-item">规则 <span>{rule_count}</span> 条</div>
        <div class="meta-item">跨度 <span>{first} — {last}</span></div>
        <div class="meta-item">更新于 <span>{datetime.now().strftime('%Y-%m-%d %H:%M')}</span></div>
      </div>
    </div>
  </div>

  <div class="container">
    <a class="rules-banner" href="rules.html">
      <div class="rb-icon">R</div>
      <div class="rb-body">
        <div class="rb-title">复盘框架累积规则全表 <span class="tag tag-danger">持续迭代</span></div>
        <div class="rb-sub">共 {rule_count} 条 · 每日闭环验证后按编号追加 · 可按编号与关键词检索</div>
      </div>
      <div class="card-arrow">→</div>
    </a>
    <div class="toolbar">
      <input class="search" id="search" type="text" placeholder="搜索日期或关键词，如 2026.11.26 或 机器人…">
      <div class="filter-btns">
        <button class="filter-btn active" data-year="all">全部</button>
        <button class="filter-btn" data-year="2026">2026</button>
      </div>
    </div>

    <div id="content">
{chr(10).join(group_html)}
    </div>
    <div class="empty" id="empty">没有匹配的复盘</div>
    <div class="footer">短线交易复盘框架 · 自动生成于每日收盘后</div>
  </div>

<script>
(function() {{
  var search = document.getElementById('search');
  var cards = Array.prototype.slice.call(document.querySelectorAll('.card'));
  var groups = Array.prototype.slice.call(document.querySelectorAll('.group'));
  var empty = document.getElementById('empty');
  var buttons = Array.prototype.slice.call(document.querySelectorAll('.filter-btn'));
  var activeYear = 'all';

  function apply() {{
    var q = search.value.trim().toLowerCase();
    var shown = 0;
    cards.forEach(function(c) {{
      var text = c.textContent.toLowerCase();
      var href = c.getAttribute('href');
      var yearOk = activeYear === 'all' || href.indexOf(activeYear) !== -1;
      var ok = yearOk && (q === '' || text.indexOf(q) !== -1);
      c.style.display = ok ? '' : 'none';
      if (ok) shown++;
    }});
    groups.forEach(function(g) {{
      var any = Array.prototype.slice.call(g.querySelectorAll('.card')).some(function(c) {{
        return c.style.display !== 'none';
      }});
      g.style.display = any ? '' : 'none';
    }});
    empty.style.display = shown === 0 ? 'block' : 'none';
  }}

  search.addEventListener('input', apply);
  buttons.forEach(function(b) {{
    b.addEventListener('click', function() {{
      buttons.forEach(function(x) {{ x.classList.remove('active'); }});
      b.classList.add('active');
      activeYear = b.getAttribute('data-year');
      apply();
    }});
  }});
}})();
</script>
</body>
</html>
'''
    INDEX.write_text(html, encoding="utf-8")


def parse_rules(text):
    """解析 RULES.md：兼容 `1. **名**（日期）：正文` 与 `**344（12/18）：...**——补充` 两种格式"""
    rules = []
    for line in text.splitlines():
        line = line.strip()
        m = RULE_LINE.match(line)
        if not m:
            continue
        num, head, rest = m.group(1), m.group(2).strip(), m.group(3).strip()
        if num is None:
            mn = RULE_NUM.match(head)
            if not mn:
                continue
            num = mn.group(1)
        md = RULE_DATE.search(head) or RULE_DATE.search(rest[:40])
        date = md.group(1) if md else ""
        body = re.sub(r"^[：:——\-]+", "", rest).strip()
        body = re.sub(r"^（\d{1,2}/\d{1,2}[^）]*）[：:]?\s*", "", body).strip()
        head = re.sub(r"^\d+（[^）]*）[：:]\s*", "", head)
        if len(head) > 80:
            cut = head.find("——")
            if cut > 0:
                body = (head[cut + 2:].strip() + ("——" + body if body else "")).strip()
                head = head[:cut].strip()
        rules.append({"num": int(num), "title": head, "body": body, "date": date})
    return rules


def fmt(s):
    s = html.escape(s or "")
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


RULES_PAGE_TPL = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>复盘框架累积规则全表 · 短线交易复盘</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, "Microsoft YaHei", "PingFang SC", sans-serif;
         background: #f0f2f5; color: #1a1a2e; line-height: 1.6; padding-bottom: 60px; }
  .container { max-width: 1000px; margin: 0 auto; padding: 0 20px; }
  .header { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            color: #fff; padding: 36px; border-radius: 0 0 20px 20px; }
  .header h1 { font-size: 28px; font-weight: 800; letter-spacing: 1px; }
  .header .subtitle { font-size: 14px; color: #a0aec0; margin-top: 8px; }
  .header .meta { display: flex; gap: 10px; margin-top: 18px; flex-wrap: wrap; }
  .meta-item { background: rgba(255,255,255,0.08); padding: 6px 16px;
               border-radius: 20px; font-size: 13px; color: #cbd5e0; }
  .meta-item span { color: #e63946; font-weight: 700; }
  .toolbar { background: #fff; margin: 24px 0 12px; padding: 16px 20px; border-radius: 12px;
             box-shadow: 0 2px 12px rgba(0,0,0,0.06); display: flex; gap: 12px;
             align-items: center; flex-wrap: wrap; }
  .search { flex: 1; min-width: 220px; padding: 10px 16px; border: 2px solid #eef0f3;
            border-radius: 10px; font-size: 14px; outline: none; }
  .search:focus { border-color: #e63946; }
  .btn { padding: 9px 15px; border: 1.5px solid #e2e8f0; border-radius: 8px; background: #fff;
         color: #4a5568; font-size: 13px; font-weight: 600; cursor: pointer;
         text-decoration: none; white-space: nowrap; }
  .btn:hover { border-color: #e63946; color: #e63946; }
  .btn-primary { background: #e63946; color: #fff; border-color: #e63946; }
  .btn-primary:hover { color: #fff; }
  .hint { font-size: 12px; color: #999; margin: 0 0 12px 2px; }
  .rules { display: flex; flex-direction: column; gap: 10px; }
  .rule { background: #fff; border-radius: 12px; padding: 16px 20px; display: flex; gap: 18px;
          box-shadow: 0 2px 12px rgba(0,0,0,0.05); border-left: 4px solid #e63946; }
  .rule-num { min-width: 52px; font-size: 20px; font-weight: 800; color: #e63946;
              text-align: center; line-height: 1.3; }
  .rule-body { flex: 1; min-width: 0; }
  .rule-title { font-size: 15px; font-weight: 700; color: #1a1a2e; margin-bottom: 5px; }
  .rule-text { font-size: 13px; color: #4a5568; white-space: normal; overflow-wrap: anywhere; }
  .rule-text strong { color: #1a1a2e; }
  .rule-meta { font-size: 11px; color: #a0aec0; margin-top: 8px; }
  .empty { text-align: center; padding: 60px 20px; color: #999; display: none; }
  .footer { text-align: center; color: #a0aec0; font-size: 12px; margin-top: 40px; line-height: 1.9; }
  .tag { display: inline-block; padding: 1px 8px; border-radius: 8px; font-size: 11px; font-weight: 600; }
  .tag-danger { background: #c0392b; color: #fff; }
  @media (max-width: 640px) {
    .header { padding: 26px 20px; border-radius: 0 0 16px 16px; }
    .header h1 { font-size: 22px; }
    .rule { padding: 14px; gap: 10px; }
    .rule-num { min-width: 40px; font-size: 16px; }
  }
</style>
</head>
<body>
  <div class="header">
    <div class="container" style="padding:0">
      <h1>复盘框架累积规则全表 <span class="tag tag-danger">持续迭代</span></h1>
      <div class="subtitle">每日收盘后由上一期观察清单闭环验证产出，编号顺延、只追加不重写</div>
      <div class="meta">
        <div class="meta-item">共 <span>__COUNT__</span> 条</div>
        <div class="meta-item">最新编号 <span>__LAST__</span></div>
        <div class="meta-item">最近立规 <span>__DATE__</span></div>
        <div class="meta-item">同步于 <span>__STAMP__</span></div>
      </div>
    </div>
  </div>

  <div class="container">
    <div class="toolbar">
      <input class="search" id="search" type="text" placeholder="搜索编号、规则名或判据关键词，如 306 / 广度 / 晋级率…">
      <button class="btn" id="order">最新在前</button>
      <a class="btn" href="RULES.md">原始 RULES.md</a>
      <a class="btn btn-primary" href="index.html">返回归档</a>
    </div>
    <div class="hint" id="hint">显示 __COUNT__ 条规则</div>
    <div class="rules" id="rules">
__CARDS__
    </div>
    <div class="empty" id="empty">没有匹配的规则</div>
    <div class="footer">
      唯一权威源文件：<code>.workbuddy/memory/RULES.md</code>，由归档同步脚本复制进本仓库并生成此页，每次更新进入 git 历史。<br>
      本页是复盘框架的记录性文档，不构成任何投资建议。
    </div>
  </div>

<script>
(function() {
  var search = document.getElementById('search');
  var wrap = document.getElementById('rules');
  var cards = Array.prototype.slice.call(wrap.querySelectorAll('.rule'));
  var empty = document.getElementById('empty');
  var hint = document.getElementById('hint');
  var order = document.getElementById('order');
  var newestFirst = true;

  function apply() {
    var q = search.value.trim().toLowerCase();
    var shown = 0;
    cards.forEach(function(c) {
      var ok = q === '' || c.textContent.toLowerCase().indexOf(q) !== -1;
      c.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    empty.style.display = shown === 0 ? 'block' : 'none';
    hint.textContent = '显示 ' + shown + ' / __COUNT__ 条规则';
  }

  search.addEventListener('input', apply);
  order.addEventListener('click', function() {
    newestFirst = !newestFirst;
    order.textContent = newestFirst ? '最新在前' : '最早在前';
    cards.reverse().forEach(function(c) { wrap.appendChild(c); });
  });

  var hash = location.hash.slice(1);
  if (/^r\d+$/.test(hash)) {
    var target = document.getElementById(hash);
    if (target) target.scrollIntoView();
  }
})();
</script>
</body>
</html>
'''


def sync_rules():
    """把唯一权威规则文件复制进仓库，并生成可检索的 rules.html"""
    if not RULES_SRC.exists():
        print(f"[sync] 警告：规则源文件不存在 {RULES_SRC}，跳过规则同步")
        return 0
    text = RULES_SRC.read_text(encoding="utf-8")
    if not RULES_DST.exists() or RULES_DST.read_bytes() != RULES_SRC.read_bytes():
        shutil.copy2(RULES_SRC, RULES_DST)

    rules = parse_rules(text)
    cards = []
    for r in rules:
        title = fmt(r["title"])
        body = fmt(r["body"]) or '<span style="color:#a0aec0">（见规则名）</span>'
        date = html.escape(r["date"])
        cards.append(f'''      <div class="rule" id="r{r['num']}">
        <div class="rule-num">{r['num']}</div>
        <div class="rule-body">
          <div class="rule-title">{title}</div>
          <div class="rule-text">{body}</div>
          <div class="rule-meta">立规 {date or '—'} · 编号 {r['num']}</div>
        </div>
      </div>''')

    page = (RULES_PAGE_TPL
            .replace("__CARDS__", "\n".join(cards))
            .replace("__COUNT__", str(len(rules)))
            .replace("__LAST__", str(max((r["num"] for r in rules), default=0)))
            .replace("__DATE__", next((r["date"] for r in reversed(rules) if r["date"]), "—"))
            .replace("__STAMP__", datetime.now().strftime("%Y-%m-%d %H:%M")))
    RULES_PAGE.write_text(page, encoding="utf-8")
    print(f"[sync] 规则全表：{len(rules)} 条 -> {RULES_PAGE}")
    return len(rules)


def git(*args):
    return subprocess.run(["git", *args], cwd=HERE, check=True,
                          capture_output=True, text=True).stdout.strip()


def main():
    POSTS.mkdir(parents=True, exist_ok=True)
    entries = copy_posts()
    rule_count = sync_rules()
    build_index(entries, rule_count)
    print(f"[sync] 站点已更新：{len(entries)} 篇复盘 / {rule_count} 条规则 -> {INDEX}")

    if not PUSH:
        print("[sync] --no-push，跳过 git 操作")
        return

    git("add", "-A")
    diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=HERE)
    if diff.returncode == 0:
        print("[sync] 无变更，跳过提交")
        return
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    git("commit", "-m", f"同步复盘归档 {stamp}")
    print("[sync] 已提交")
    out = git("push", "origin", "HEAD")
    if out:
        print(out)
    print("[sync] 已推送到 GitHub")


if __name__ == "__main__":
    main()
