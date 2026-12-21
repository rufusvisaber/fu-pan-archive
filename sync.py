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
import csv
import html
import json
import os
import re
import sys
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / "work"
MEM = ROOT / ".workbuddy" / "memory"
POSTS = HERE / "posts"
NOTES = HERE / "notes"
TEMPLATES = HERE / "templates"
INDEX = HERE / "index.html"
MEMORY_SRC = MEM / "MEMORY.md"
AUTO_LOG = MEM / "automations" / "eb4cbfbb-92f9-4c69-bc57-e56030cdb0a2" / "memory.md"
RULES_SRC = MEM / "RULES.md"
RULES_DST = HERE / "RULES.md"
RULES_PAGE = HERE / "rules.html"
SENTIMENT_CSV = HERE / "sentiment.csv"
DATA_PAGE = HERE / "data.html"
FINDINGS_MD = HERE / "findings.md"
FINDINGS_PAGE = HERE / "findings.html"
RULES_INDEX = HERE / "rules-index.json"
RUNLOG = HERE / "RUNLOG.md"
NODES_JSON = HERE / "nodes.json"
JOURNAL_PAGE = HERE / "journal.html"
PLAYBOOK_MD = HERE / "PLAYBOOK.md"
PLAYBOOK_PAGE = HERE / "playbook.html"
PATTERN = re.compile(r"^duanxian-fupan-(\d{8})\.html$")
NOTE_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
RULE_LINE = re.compile(r"^(?:(\d+)\.\s+)?\*\*(.+?)\*\*(.*)$")
RULE_NUM = re.compile(r"^(\d+)（")
RULE_DATE = re.compile(r"（(\d{1,2}/\d{1,2})")
REF_PATTERN = re.compile(r"规则\s*(\d+)|被\s*(\d+)\s*(?:修正|细化|限定|推翻|推广)|细化\s*(\d+)")
CLOSURE = re.compile(r"闭环\s*(\d+)✅\s*[／/]\s*(\d+)◐(?:\s*[／/]\s*(\d+)❌)?")
SPACE_URL = re.compile(r"https://www\.workbuddy\.cn/space/d/([A-Za-z0-9]+)")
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
    nav = []
    for href, label in NAV_ITEMS:
        on = ' class="on"' if href == "index.html" else ""
        nav.append(f'<a href="{href}"{on}>{label}</a>')
    nav_html = "\n      ".join(nav)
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

  .nav {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 20px 0 4px; }}
  .nav a {{
    padding: 8px 15px; background: #fff; border: 1.5px solid #e2e8f0; border-radius: 8px;
    color: #4a5568; font-size: 13px; font-weight: 600; text-decoration: none;
  }}
  .nav a:hover {{ border-color: #e63946; color: #e63946; }}
  .nav a.on {{ background: #e63946; color: #fff; border-color: #e63946; }}

  .rules-banner {{
    background: #fff; margin-top: 16px; padding: 18px 20px; border-radius: 12px;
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
    <div class="nav">
      {nav_html}
    </div>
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


def fmt(s, nums=None):
    s = html.escape(s or "")
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    if nums:
        def link(m):
            n = int(m.group(1))
            return f'<a href="#r{n}">规则 {n}</a>' if n in nums else m.group(0)
        s = re.sub(r"规则\s*(\d+)", link, s)
    return s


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
    nums = build_rules_index(rules)
    cards = []
    for r in rules:
        title = fmt(r["title"], nums)
        body = fmt(r["body"], nums) or '<span style="color:#a0aec0">（见规则名）</span>'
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


PAGE_TPL = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, "Microsoft YaHei", "PingFang SC", sans-serif;
         background: #f0f2f5; color: #1a1a2e; line-height: 1.6; padding-bottom: 60px; }
  .container { max-width: 1000px; margin: 0 auto; padding: 0 20px; }
  .header { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            color: #fff; padding: 36px; border-radius: 0 0 20px 20px; }
  .header h1 { font-size: 27px; font-weight: 800; letter-spacing: 1px; }
  .header .subtitle { font-size: 14px; color: #a0aec0; margin-top: 8px; }
  .header .meta { display: flex; gap: 10px; margin-top: 18px; flex-wrap: wrap; }
  .meta-item { background: rgba(255,255,255,0.08); padding: 6px 16px;
               border-radius: 20px; font-size: 13px; color: #cbd5e0; }
  .meta-item span { color: #e63946; font-weight: 700; }
  .nav { display: flex; gap: 8px; flex-wrap: wrap; margin: 20px 0 4px; }
  .nav a { padding: 8px 15px; background: #fff; border: 1.5px solid #e2e8f0; border-radius: 8px;
           color: #4a5568; font-size: 13px; font-weight: 600; text-decoration: none; }
  .nav a:hover { border-color: #e63946; color: #e63946; }
  .nav a.on { background: #e63946; color: #fff; border-color: #e63946; }
  .card { background: #fff; border-radius: 12px; padding: 20px; margin-top: 18px;
          box-shadow: 0 2px 12px rgba(0,0,0,0.05); border-left: 4px solid #e63946; }
  .card h2 { font-size: 16px; font-weight: 700; margin-bottom: 12px; }
  .chart svg { width: 100%; height: auto; display: block; }
  .legend { font-size: 12px; color: #718096; margin-top: 8px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th { background: #c0392b; color: #fff; padding: 9px 8px; text-align: left;
       border-bottom: 3px solid #e63946; white-space: nowrap; }
  td { padding: 8px; border-bottom: 1px solid #eef0f3; color: #4a5568; }
  tr:hover td { background: #fafbfc; }
  .items { display: flex; flex-direction: column; gap: 10px; }
  .item { background: #fff; border-radius: 10px; padding: 14px 18px;
          box-shadow: 0 2px 10px rgba(0,0,0,0.05); border-left: 4px solid #e63946; }
  .item-date { font-size: 12px; color: #e63946; font-weight: 700; margin-bottom: 4px; }
  .item-text { font-size: 13px; color: #4a5568; }
  .item-text a { color: #185fa5; }
  .toolbar { margin: 18px 0 10px; display: flex; gap: 10px; flex-wrap: wrap; }
  .search { flex: 1; min-width: 220px; padding: 10px 16px; border: 2px solid #eef0f3;
            border-radius: 10px; font-size: 14px; outline: none; }
  .search:focus { border-color: #e63946; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; font-family: "Microsoft YaHei", sans-serif;
        font-size: 13px; color: #4a5568; line-height: 1.8; }
  .footer { text-align: center; color: #a0aec0; font-size: 12px; margin-top: 36px; line-height: 1.9; }
  .tag { display: inline-block; padding: 1px 8px; border-radius: 8px; font-size: 11px;
         font-weight: 600; background: #c0392b; color: #fff; }
  @media (max-width: 640px) {
    .header { padding: 26px 20px; border-radius: 0 0 16px 16px; }
    .header h1 { font-size: 21px; }
    .card { padding: 14px; }
  }
</style>
</head>
<body>
  <div class="header">
    <div class="container" style="padding:0">
      <h1>__HEADING__</h1>
      <div class="subtitle">__SUBTITLE__</div>
      <div class="meta">__META__</div>
    </div>
  </div>
  <div class="container">
    <div class="nav">__NAV__</div>
__BODY__
    <div class="footer">__FOOTER__</div>
  </div>
__SCRIPT__
</body>
</html>
'''

NAV_ITEMS = [
    ("index.html", "复盘归档"),
    ("rules.html", "规则全表"),
    ("data.html", "时序数据"),
    ("findings.html", "元发现"),
    ("journal.html", "日志索引"),
    ("playbook.html", "执行手册"),
]

FOOTER_TEXT = "短线交易复盘框架 · 由 gh-pages/sync.py 自动重建并同步到 git · 不构成任何投资建议"


def render_page(title, heading, subtitle, meta, body, current, script="", footer=FOOTER_TEXT):
    nav_list = []
    for href, label in NAV_ITEMS:
        on = ' class="on"' if href == current else ""
        nav_list.append(f'<a href="{href}"{on}>{label}</a>')
    nav = "\n      ".join(nav_list)
    meta_html = "\n        ".join(f'<div class="meta-item">{k} <span>{v}</span></div>' for k, v in meta)
    out = (PAGE_TPL.replace("__TITLE__", title)
           .replace("__HEADING__", heading)
           .replace("__SUBTITLE__", subtitle)
           .replace("__META__", meta_html)
           .replace("__NAV__", nav)
           .replace("__BODY__", body)
           .replace("__FOOTER__", footer)
           .replace("__SCRIPT__", script))
    return out


def line_chart(labels, series, height=210):
    """series: list of (name, color, values)；生成无外部依赖的内联 SVG 折线图"""
    w, pad_l, pad_r, pad_t, pad_b = 920, 52, 14, 18, 34
    h = height
    vals = [v for _, _, vs in series for v in vs if v is not None]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    if hi == lo:
        hi = lo + 1
    span = hi - lo
    lo -= span * 0.08
    hi += span * 0.08
    def xy(i, v):
        x = pad_l + (w - pad_l - pad_r) * (i / max(1, len(labels) - 1))
        y = pad_t + (h - pad_t - pad_b) * (1 - (v - lo) / (hi - lo))
        return x, y
    parts = []
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        y = pad_t + (h - pad_t - pad_b) * (1 - k / 4)
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w-pad_r}" y2="{y:.1f}" stroke="#eef0f3" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l-8}" y="{y+4:.1f}" text-anchor="end" font-size="11" fill="#a0aec0">{v:.1f}</text>')
    for name, color, vs in series:
        pts = " ".join(f"{xy(i,v)[0]:.1f},{xy(i,v)[1]:.1f}" for i, v in enumerate(vs) if v is not None)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>')
        for i, v in enumerate(vs):
            if v is not None and len(vs) <= 40:
                x, y = xy(i, v)
                parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{color}"/>')
    if labels:
        parts.append(f'<text x="{pad_l}" y="{h-8}" font-size="11" fill="#a0aec0">{html.escape(str(labels[0]))}</text>')
        parts.append(f'<text x="{w-pad_r}" y="{h-8}" text-anchor="end" font-size="11" fill="#a0aec0">{html.escape(str(labels[-1]))}</text>')
    svg = f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="趋势图">' + "".join(parts) + "</svg>"
    legend = " · ".join(f'<span style="color:{c}">━</span> {html.escape(n)}' for n, c, _ in series)
    return f'<div class="chart">{svg}<div class="legend">{legend}</div></div>'


def clean_cell(c):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip()


def first_num(s):
    x = re.search(r"[\d.]+", s or "")
    return float(x.group()) if x else None


def to_trillion(s):
    v = first_num(s)
    if v is None:
        return None
    if "万亿" in (s or ""):
        return v
    if "亿" in (s or ""):
        return round(v / 10000, 4)
    return v


def table_rows(table_html):
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table_html, re.S):
        out.append([clean_cell(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)])
    return out


def map_header(header):
    """表头随时间演化（4/5/6/7 列），按列名映射而不是写死列序"""
    idx = {}
    for i, h in enumerate(header):
        h = h.strip()
        if "日期" in h:
            idx["date"] = i
        elif "涨停／跌停" in h or "涨停/跌停" in h:
            idx["pair"] = i
        elif h.startswith("涨停"):
            idx["zt"] = i
        elif h.startswith("跌停"):
            idx["dt"] = i
        elif "最高板" in h or "高度" in h or "最高" in h:
            idx["height"] = i
        elif "广度" in h or "上涨占比" in h:
            idx["breadth"] = i
        elif "成交" in h or "量能" in h:
            idx["amount"] = i
        elif "关键读数" in h or "备注" in h or "读数" in h:
            idx["note"] = i
        elif "定性" in h or "特征" in h or "周期" in h:
            idx.setdefault("label", i)
    return idx


def cell(cells, idx, key):
    i = idx.get(key)
    return cells[i] if i is not None and i < len(cells) else ""


def extract_sentiment():
    """情绪周期表每期只保留滚动窗口且列结构有演化，需合并全部期次并按表头对齐去重"""
    merged = {}
    for p in sorted(WORK.glob("duanxian-fupan-*.html")):
        m = PATTERN.match(p.name)
        if not m:
            continue
        fdate = datetime.strptime(m.group(1), "%Y%m%d")
        text = p.read_text(encoding="utf-8", errors="ignore")
        tm = re.search(r"④ 情绪周期定位.*?<table[^>]*>(.*?)</table>", text, re.S)
        if not tm:
            continue
        rows = table_rows(tm.group(1))
        if not rows:
            continue
        idx = map_header(rows[0])
        if "date" not in idx:
            continue
        for cells in rows[1:]:
            dm = re.match(r"^(\d{1,2})/(\d{1,2})", cell(cells, idx, "date"))
            if not dm:
                continue
            mm, dd = int(dm.group(1)), int(dm.group(2))
            year = fdate.year - (1 if mm > fdate.month else 0)
            try:
                date = f"{year}-{mm:02d}-{dd:02d}"
                dt_obj = datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                continue
            pair = re.match(r"(\d+)\s*[／/]\s*(\d+)", cell(cells, idx, "pair"))
            zt = pair.group(1) if pair else cell(cells, idx, "zt")
            dt = pair.group(2) if pair else cell(cells, idx, "dt")
            note = cell(cells, idx, "note")
            cm = CLOSURE.search(note)
            zt_num, dt_num = first_num(zt), first_num(dt)
            merged[date] = {
                "date": date,
                "weekday": WEEKDAYS[dt_obj.weekday()],
                "label": cell(cells, idx, "label"),
                "zt": int(zt_num) if zt_num is not None else "",
                "dt": int(dt_num) if dt_num is not None else "",
                "height": first_num(cell(cells, idx, "height")),
                "breadth": first_num(cell(cells, idx, "breadth")),
                "amount": to_trillion(cell(cells, idx, "amount")),
                "note": note,
                "ok": int(cm.group(1)) if cm else "",
                "partial": int(cm.group(2)) if cm else "",
                "miss": int(cm.group(3)) if cm and cm.group(3) else "",
                "source": p.name,
            }
    return [merged[k] for k in sorted(merged)]


def build_sentiment():
    rows = extract_sentiment()
    if not rows:
        print("[sync] 警告：未抽到情绪周期数据")
        return 0
    fields = ["date", "weekday", "label", "zt", "dt", "height", "breadth", "amount",
              "ok", "partial", "miss", "note", "source"]
    try:
        with SENTIMENT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    except PermissionError:
        print(f"[sync] 警告：{SENTIMENT_CSV.name} 被其他进程占用（共享读锁），本次跳过 CSV 磁盘写入，内存数据继续生成 data.html")

    labels = [r["date"][5:] for r in rows]
    breadth = [r["breadth"] for r in rows]
    amount = [r["amount"] for r in rows]
    zt = [float(r["zt"]) if r["zt"] else None for r in rows]
    dt = [float(r["dt"]) if r["dt"] else None for r in rows]
    hit = []
    for r in rows:
        tot = sum(x for x in (r["ok"], r["partial"], r["miss"]) if isinstance(x, int))
        hit.append(round(100 * r["ok"] / tot, 1) if tot and isinstance(r["ok"], int) else None)
    valid_hit = [v for v in hit if v is not None]

    def chart_card(title, series, count):
        return (f'<div class="card"><h2>{title}</h2>'
                f'<div class="legend">有效数据 {count} / {len(rows)} 期 · 缺口来自早期表格列结构尚未引入该字段</div>'
                + line_chart(labels, series) + '</div>')

    body = []
    body.append(chart_card("市场广度（上涨占比 %）", [("广度", "#e63946", breadth)],
                           sum(1 for v in breadth if v is not None)))
    body.append(chart_card("涨停 / 跌停家数", [("涨停", "#e63946", zt), ("跌停", "#2ecc71", dt)],
                           sum(1 for v in zt if v is not None)))
    body.append(chart_card("两市成交额（万亿）", [("成交额", "#185fa5", amount)],
                           sum(1 for v in amount if v is not None)))
    if valid_hit:
        body.append(chart_card("闭环清单命中率（✅ / 计分条目，%）", [("命中率", "#ba7517", hit)],
                               len(valid_hit)))
    trs = []
    for r in reversed(rows):
        trs.append("<tr>" + "".join(
            f"<td>{html.escape(str(r[k]) if r[k] is not None else '')}</td>"
            for k in ("date", "label", "zt", "dt", "breadth", "amount", "ok", "partial")) + "</tr>")
    body.append('<div class="card"><h2>全量时序表（' + str(len(rows)) + ' 期）</h2>'
                '<div style="overflow-x:auto"><table><thead><tr>'
                '<th>日期</th><th>定性</th><th>涨停</th><th>跌停</th><th>广度%</th><th>成交</th><th>✅</th><th>◐</th>'
                '</tr></thead><tbody>' + "".join(trs) + '</tbody></table></div></div>')
    page = render_page(
        title="情绪周期时序库 · 短线交易复盘",
        heading="情绪周期时序库",
        subtitle="由 62 期复盘第 ④ 节滚动表格合并去重而成，每次同步自动重建",
        meta=[("共", f"{len(rows)} 期"), ("跨度", f"{rows[0]['date']} — {rows[-1]['date']}"),
              ("最新广度", f"{rows[-1]['breadth']}%"), ("更新于", datetime.now().strftime("%Y-%m-%d %H:%M"))],
        body="\n    ".join(body), current="data.html",
        footer="数据源：sentiment.csv · 由 gh-pages/sync.py 自动重建 · 不构成任何投资建议")
    DATA_PAGE.write_text(page, encoding="utf-8")
    print(f"[sync] 时序库：{len(rows)} 期 -> {SENTIMENT_CSV} / {DATA_PAGE}")
    return len(rows)


def build_rules_index(rules):
    """从规则正文抽「规则 N」「被 N 修正」「细化 N」等互引，生成可检索的引用网络"""
    nums = {r["num"] for r in rules}
    refs = {}
    for r in rules:
        found = set()
        for m in REF_PATTERN.finditer(r["title"] + " " + r["body"]):
            n = next((int(g) for g in m.groups() if g), None)
            if n and n in nums and n != r["num"]:
                found.add(n)
        refs[r["num"]] = sorted(found)
    ref_by = {n: [] for n in nums}
    for n, rs in refs.items():
        for t in rs:
            ref_by[t].append(n)
    data = {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total": len(rules),
        "source": ".workbuddy/memory/RULES.md",
        "rules": [{"num": r["num"], "date": r["date"], "title": r["title"],
                   "refs": refs[r["num"]], "ref_by": sorted(ref_by[r["num"]])}
                  for r in sorted(rules, key=lambda x: x["num"])],
    }
    RULES_INDEX.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[sync] 引用网络：{len(rules)} 节点 / {sum(len(v) for v in refs.values())} 条引用 -> {RULES_INDEX.name}")
    return nums


def build_findings():
    """MEMORY.md 第五节「元发现」→ 独立时间线文件与可检索页面"""
    if not MEMORY_SRC.exists():
        return 0
    text = MEMORY_SRC.read_text(encoding="utf-8")
    sec = re.search(r"^## 五、元发现.*?$", text, re.M)
    block = text[sec.end():] if sec else ""
    nums = {r["num"] for r in parse_rules(RULES_DST.read_text(encoding="utf-8"))} if RULES_DST.exists() else set()
    entries = []
    for line in block.splitlines():
        m = re.match(r"^- ([\d/—\-]+)：(.+)$", line.strip())
        if not m:
            continue
        raw, body = m.group(1), m.group(2).strip()
        dm = re.match(r"(\d{1,2})/(\d{1,2})", raw)
        if not dm:
            continue
        mm, dd = int(dm.group(1)), int(dm.group(2))
        date = f"2026-{mm:02d}-{dd:02d}"
        display = date if raw == f"{mm}/{dd}" else f"{date}（{raw}）"
        entries.append({"date": date, "display": display, "text": body})
    entries.sort(key=lambda x: x["date"])
    if not entries:
        return 0

    md = ["# 元发现时间线（跨期 · 每行一句结论）", "",
          f"> 源：`.workbuddy/memory/MEMORY.md` 第五节；共 {len(entries)} 条，由 sync.py 自动重建并同步到 git。", ""]
    for e in entries:
        md += [f"## {e['display']}", "", f"- {e['text']}", ""]
    FINDINGS_MD.write_text("\n".join(md), encoding="utf-8")

    def link_nums(s):
        def rep(m):
            n = int(m.group(1))
            return f'<a href="rules.html#r{n}">（{n}）</a>' if n in nums else m.group(0)
        return re.sub(r"（(\d{1,3})）", rep, html.escape(s))
    items = []
    for e in entries:
        items.append(f'<div class="item"><div class="item-date">{e["display"]}</div>'
                     f'<div class="item-text">{link_nums(e["text"])}</div></div>')
    body = ('<div class="toolbar"><input class="search" id="q" type="text" '
            'placeholder="搜索结论或规则编号…"></div>'
            '<div class="items" id="items">' + "\n      ".join(items) + '</div>'
            '<div class="card" id="empty" style="display:none">没有匹配的元发现</div>')
    script = '''<script>
(function(){ var q=document.getElementById('q'), items=Array.prototype.slice.call(document.querySelectorAll('.item'));
  q.addEventListener('input',function(){ var v=q.value.trim().toLowerCase(), n=0;
    items.forEach(function(c){ var ok=!v||c.textContent.toLowerCase().indexOf(v)!==-1;
      c.style.display=ok?'':'none'; if(ok)n++; });
    document.getElementById('empty').style.display=n?'none':'block'; }); })();
</script>'''
    page = render_page(
        title="元发现时间线 · 短线交易复盘",
        heading="元发现时间线",
        subtitle="跨期结论：框架为什么演化，是规则全表的解释层",
        meta=[("共", f"{len(entries)} 条"), ("跨度", f"{entries[0]['date']} — {entries[-1]['date']}"),
              ("源", "MEMORY.md 五")],
        body=body, current="findings.html", script=script)
    FINDINGS_PAGE.write_text(page, encoding="utf-8")
    print(f"[sync] 元发现：{len(entries)} 条 -> {FINDINGS_MD.name} / {FINDINGS_PAGE.name}")
    return len(entries)


def readable_md(title, heading, subtitle, meta, text, current):
    body = '<div class="card"><pre>' + html.escape(text) + '</pre></div>'
    return render_page(title, heading, subtitle, meta, body, current)


def archive_notes():
    """57 篇当日日志全文进 git，并生成可读页与时间线索引"""
    NOTES.mkdir(parents=True, exist_ok=True)
    files = []
    for src in sorted(MEM.glob("????-??-??.md")):
        m = NOTE_PATTERN.match(src.name)
        if not m:
            continue
        date = m.group(1)
        dst_md = NOTES / src.name
        if not dst_md.exists() or dst_md.read_bytes() != src.read_bytes():
            shutil.copy2(src, dst_md)
        text = src.read_text(encoding="utf-8")
        page = readable_md(
            title=f"复盘日志 {date}", heading=f"复盘日志 · {date}",
            subtitle="当日行情要点、闭环验证、新增规则与数据缺口",
            meta=[("日期", date), ("源", src.name)],
            text=text, current="journal.html")
        (NOTES / f"{date}.html").write_text(page, encoding="utf-8")
        files.append(date)
    files.sort(reverse=True)
    items = []
    for d in files:
        items.append(f'<div class="item"><div class="item-date">{d}</div>'
                     f'<div class="item-text"><a href="notes/{d}.html">查看当日日志</a> · '
                     f'<a href="notes/{d}.md">Markdown 源</a></div></div>')
    body = ('<div class="toolbar"><input class="search" id="q" type="text" placeholder="搜索日期…"></div>'
            '<div class="items" id="items">' + "\n      ".join(items) + '</div>')
    script = '''<script>
(function(){ var q=document.getElementById('q'), items=Array.prototype.slice.call(document.querySelectorAll('.item'));
  q.addEventListener('input',function(){ var v=q.value.trim();
    items.forEach(function(c){ c.style.display=!v||c.textContent.indexOf(v)!==-1?'':'none'; }); }); })();
</script>'''
    page = render_page(
        title="复盘日志索引 · 短线交易复盘",
        heading="复盘日志索引",
        subtitle="每日日志全文归档，含行情要点、闭环计分、新增规则与数据缺口",
        meta=[("共", f"{len(files)} 篇"), ("跨度", f"{files[-1] if files else '-'} — {files[0] if files else '-'}")],
        body=body, current="journal.html", script=script)
    JOURNAL_PAGE.write_text(page, encoding="utf-8")
    print(f"[sync] 日志归档：{len(files)} 篇 -> notes/ + {JOURNAL_PAGE.name}")
    return len(files)


def build_runlog():
    """52 次自动化执行记忆全文入库，供运维追溯"""
    if not AUTO_LOG.exists():
        return 0
    text = AUTO_LOG.read_text(encoding="utf-8")
    head = ("# 自动化执行记忆（RUNLOG）\n\n"
            "> 源：`.workbuddy/memory/automations/eb4cbfbb-.../memory.md`；"
            "记录每次运行的数据甄别、自检、导入节点与新增规则编号。由 sync.py 自动重建。\n\n---\n\n")
    content = head + text.removeprefix("# 自动化执行记忆：每日 A 股收盘短线复盘\n").lstrip("\n")
    RUNLOG.write_text(content, encoding="utf-8")
    n = len(re.findall(r"^## 20\d\d-", text, re.M))
    print(f"[sync] 执行记忆：{n} 次运行 -> {RUNLOG.name}")
    return n


def build_nodes():
    """资料库协作态节点 URL 与日期的映射"""
    if not AUTO_LOG.exists():
        return 0
    text = AUTO_LOG.read_text(encoding="utf-8")
    parts = re.split(r"^## (20\d\d-\d\d-\d\d).*$", text, flags=re.M)
    seen = set()
    nodes = []
    for i in range(1, len(parts), 2):
        date, block = parts[i], parts[i + 1]
        for m in SPACE_URL.finditer(block):
            nid = m.group(1)
            if (date, nid) in seen:
                continue
            seen.add((date, nid))
            nodes.append({"date": date, "node_id": nid, "url": m.group(0)})
    nodes.sort(key=lambda x: x["date"])
    data = {"generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "total": len(nodes), "source": "自动化执行记忆中的资料库导入记录", "nodes": nodes}
    NODES_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[sync] 资料库节点：{len(nodes)} 个 -> {NODES_JSON.name}")
    return len(nodes)


def build_playbook():
    """版式铁律 / 执行定式 / 踩坑清单固化成手册，版式母本一并入库"""
    if not MEMORY_SRC.exists():
        return False
    text = MEMORY_SRC.read_text(encoding="utf-8")
    cut = re.search(r"^## 四、", text, re.M)
    core = text[:cut.start()].rstrip() if cut else text
    content = ("# 复盘执行手册（PLAYBOOK）\n\n"
               "> 源：`.workbuddy/memory/MEMORY.md` 第一至三节；由 sync.py 自动重建并同步到 git。\n"
               "> 规则正文不在此处，规则全表见 `RULES.md`。\n\n---\n\n" + core + "\n")
    PLAYBOOK_MD.write_text(content, encoding="utf-8")
    page = readable_md(
        title="复盘执行手册 · 短线交易复盘",
        heading="复盘执行手册",
        subtitle="版式铁律、执行定式、已踩过的坑与定时任务配置",
        meta=[("源", "MEMORY.md 一~三节"), ("更新于", datetime.now().strftime("%Y-%m-%d"))],
        text=core, current="playbook.html")
    PLAYBOOK_PAGE.write_text(page, encoding="utf-8")

    TEMPLATES.mkdir(parents=True, exist_ok=True)
    copied = 0
    for name in ("tpl_head.html", "tpl_tail.html"):
        src = WORK / name
        if src.exists():
            dst = TEMPLATES / name
            if not dst.exists() or dst.read_bytes() != src.read_bytes():
                shutil.copy2(src, dst)
            copied += 1
    print(f"[sync] 执行手册 + {copied} 份版式母本 -> {PLAYBOOK_MD.name} / templates/")
    return True


def git(*args):
    return subprocess.run(["git", *args], cwd=HERE, check=True,
                          capture_output=True, text=True).stdout.strip()


def main():
    POSTS.mkdir(parents=True, exist_ok=True)
    (HERE / ".nojekyll").touch(exist_ok=True)
    gi = HERE / ".gitignore"
    if not gi.exists() or "__pycache__" not in gi.read_text(encoding="utf-8"):
        gi.write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
    entries = copy_posts()
    rule_count = sync_rules()
    sentiment_count = build_sentiment()
    finding_count = build_findings()
    note_count = archive_notes()
    run_count = build_runlog()
    node_count = build_nodes()
    build_playbook()
    build_index(entries, rule_count)
    print(f"[sync] 站点已更新：{len(entries)} 篇复盘 / {rule_count} 条规则 / "
          f"{sentiment_count} 期时序 / {finding_count} 条元发现 / {note_count} 篇日志 / "
          f"{run_count} 次运行 / {node_count} 个节点 -> {INDEX}")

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
