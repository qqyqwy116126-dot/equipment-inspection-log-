#!/usr/bin/env python3
"""设备点检记录网页版：在浏览器里查看、新增、修改、删除和下载点检记录。"""

import argparse
import csv
import html
import io
import os
import socket
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

from app import (
    FIELDS,
    compute_stats,
    filter_records,
    find_record,
    load_records,
    next_id,
    parse_day,
    resolve_data_file,
    save_records,
    sorted_records,
)

HOST = "0.0.0.0"
DEFAULT_PORT = 8000
LOCK = threading.Lock()

PAGE_CSS = """
:root {
  --bg: #f4f6f8;
  --card: #ffffff;
  --text: #1f2933;
  --muted: #5f6b76;
  --line: #d9e2ec;
  --accent: #0b6e4f;
  --accent-dark: #08543c;
  --danger: #b42318;
  --danger-bg: #fdecea;
  --warn-bg: #fff4e5;
  --ok: #0b6e4f;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
  font-size: 16px;
}
header, main, footer {
  width: min(960px, 100%);
  margin: 0 auto;
  padding: 16px;
}
header {
  padding-bottom: 8px;
}
h1 { margin: 0 0 8px; font-size: 1.4rem; }
h2 { margin: 0 0 12px; font-size: 1.15rem; }
p { margin: 0 0 12px; }
.muted { color: var(--muted); }
nav {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 12px 0 0;
}
nav a, .btn, button, input[type="submit"] {
  display: inline-block;
  border: 0;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 1rem;
  text-decoration: none;
  cursor: pointer;
}
nav a, .btn {
  background: #e4e7eb;
  color: var(--text);
}
.btn-primary, button.primary, input[type="submit"].primary {
  background: var(--accent);
  color: #fff;
}
.btn-danger, button.danger {
  background: var(--danger);
  color: #fff;
}
.card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 16px;
}
.stats {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.stat {
  flex: 1 1 140px;
  background: #eef6f2;
  border-radius: 10px;
  padding: 12px;
}
.stat strong { display: block; font-size: 1.4rem; }
label { display: block; font-weight: 600; margin: 12px 0 6px; }
input[type="text"], input[type="date"], select, textarea {
  width: 100%;
  font-size: 16px;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fff;
}
textarea { min-height: 88px; resize: vertical; }
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.row > div { flex: 1 1 180px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.errors {
  background: var(--danger-bg);
  color: var(--danger);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
}
.errors ul { margin: 0; padding-left: 18px; }
.notice {
  background: #e8f5ee;
  color: var(--ok);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
}
.table-wrap { overflow-x: auto; }
table {
  width: 100%;
  border-collapse: collapse;
  min-width: 720px;
}
th, td {
  border-bottom: 1px solid var(--line);
  padding: 10px 8px;
  text-align: left;
  vertical-align: top;
  word-break: break-word;
}
th { background: #f8fafc; font-size: 0.92rem; white-space: nowrap; }
tr.abnormal { background: var(--warn-bg); }
.record-actions a {
  display: inline-block;
  min-width: 44px;
  min-height: 44px;
  line-height: 44px;
  padding: 0 8px;
  margin-right: 4px;
}
.cards-mobile { display: none; }
.record-card {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 12px;
  margin-bottom: 12px;
}
.record-card.abnormal { background: var(--warn-bg); }
.record-card h3 { margin: 0 0 8px; font-size: 1.05rem; }
.record-card p { margin: 0 0 6px; }
.tag {
  display: inline-block;
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 0.9rem;
  font-weight: 600;
}
.tag-ok { background: #e8f5ee; color: var(--ok); }
.tag-bad { background: #fde8d0; color: #9a3412; }
.record-actions a { margin-right: 8px; }
.empty { color: var(--muted); padding: 12px 0; }
footer { color: var(--muted); font-size: 0.9rem; padding-top: 0; }
.check-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  min-height: 44px;
}
.check-row label { margin: 0; font-weight: 600; }
input[type="checkbox"] {
  width: 22px;
  height: 22px;
}
.bar-track {
  background: #e4e7eb;
  border-radius: 999px;
  height: 10px;
  min-width: 72px;
  overflow: hidden;
}
.bar-fill {
  background: var(--accent);
  height: 10px;
  border-radius: 999px;
}
.bar-fill.bad { background: #c2410c; }
.stats-wrap { overflow-x: auto; }
.stats-table { min-width: 480px; }
.stats-table .num { white-space: nowrap; }
.stats-table th:first-child,
.stats-table td:first-child { white-space: nowrap; }
.stats-cards { display: none; }
@media (max-width: 720px) {
  header, main, footer { padding: 12px; }
  h1 { font-size: 1.25rem; }
  .table-wrap { display: none; }
  .cards-mobile { display: block; }
  .stats-device-wrap { display: none; }
  .stats-cards { display: block; }
  .stats-table { min-width: 0; }
}
"""


def e(value):
    return html.escape("" if value is None else str(value), quote=True)


def first(form, key, default=""):
    values = form.get(key)
    if not values:
        return default
    return values[0]


def query_string(name="", day="", date_from="", date_to="", abnormal_only=False):
    params = {}
    if name:
        params["name"] = name
    if day:
        params["day"] = day
    if date_from:
        params["from"] = date_from
    if date_to:
        params["to"] = date_to
    if abnormal_only:
        params["abnormal"] = "1"
    return ("?" + urlencode(params)) if params else ""


def parse_filters(query):
    name = first(query, "name").strip()
    day = first(query, "day").strip()
    date_from = first(query, "from").strip()
    date_to = first(query, "to").strip()
    abnormal_raw = first(query, "abnormal").strip().lower()
    abnormal_only = abnormal_raw in ("1", "on", "true", "yes", "异常")
    errors = []
    if day and not parse_day(day):
        errors.append("筛选日期必须写成 2026-12-30 这样的格式。")
    if date_from and not parse_day(date_from):
        errors.append("开始日期必须写成 2026-12-30 这样的格式。")
    if date_to and not parse_day(date_to):
        errors.append("结束日期必须写成 2026-12-30 这样的格式。")
    if date_from and date_to and parse_day(date_from) and parse_day(date_to) and date_from > date_to:
        errors.append("开始日期不能晚于结束日期。")
    return {
        "name": name,
        "day": day,
        "date_from": date_from,
        "date_to": date_to,
        "abnormal_only": abnormal_only,
        "errors": errors,
    }


def has_filters(filters):
    return bool(
        filters.get("name")
        or filters.get("day")
        or filters.get("date_from")
        or filters.get("date_to")
        or filters.get("abnormal_only")
    )


def page(title, body, notice=""):
    notice_html = f'<div class="notice">{e(notice)}</div>' if notice else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)} · 设备点检记录</title>
  <style>{PAGE_CSS}</style>
</head>
<body>
  <header>
    <h1>设备点检记录</h1>
    <p class="muted">在手机或电脑浏览器里查看和登记日常点检。</p>
    <nav>
      <a href="/">查看记录</a>
      <a href="/stats">统计</a>
      <a href="/add">新增记录</a>
      <a href="/export">下载表格</a>
    </nav>
  </header>
  <main>
    {notice_html}
    {body}
  </main>
  <footer>记录保存在本机的 records.csv，命令行程序 app.py 也能看到同一份数据。</footer>
</body>
</html>
"""


def error_list(errors):
    if not errors:
        return ""
    items = "".join(f"<li>{e(item)}</li>" for item in errors)
    return f'<div class="errors"><ul>{items}</ul></div>'


def status_tag(status):
    if status == "异常":
        return '<span class="tag tag-bad">异常</span>'
    return f'<span class="tag tag-ok">{e(status or "正常")}</span>'


def validate_record(form, default_day=None):
    errors = []
    name = first(form, "设备名称").strip()
    raw_day = first(form, "点检日期").strip()
    status = first(form, "是否正常").strip()
    work = first(form, "维护内容").strip()
    issue = first(form, "异常现象").strip()
    result = first(form, "处理结果").strip()

    if not name:
        errors.append("设备名称不能为空。")

    if not raw_day:
        day = default_day or date.today().isoformat()
    else:
        day = parse_day(raw_day)
        if not day:
            errors.append("点检日期必须写成 2026-12-30 这样的格式。")
            day = raw_day

    if status not in ("正常", "异常"):
        errors.append("是否正常只能选「正常」或「异常」。")

    data = {
        "设备名称": name,
        "点检日期": day if isinstance(day, str) else "",
        "是否正常": status,
        "维护内容": work,
        "异常现象": issue,
        "处理结果": result,
    }
    return data, errors


def record_form(action, data, errors, submit_label, number=""):
    today = date.today().isoformat()
    day_value = data.get("点检日期") or today
    status = data.get("是否正常") or "正常"
    hidden = f'<input type="hidden" name="编号" value="{e(number)}">' if number else ""
    return f"""
    <section class="card">
      <h2>{e(submit_label)}</h2>
      {error_list(errors)}
      <form method="post" action="{e(action)}">
        {hidden}
        <label for="设备名称">设备名称（必填）</label>
        <input id="设备名称" name="设备名称" type="text" value="{e(data.get("设备名称", ""))}" required>
        <div class="row">
          <div>
            <label for="点检日期">点检日期</label>
            <input id="点检日期" name="点检日期" type="date" value="{e(day_value)}">
          </div>
          <div>
            <label for="是否正常">是否正常</label>
            <select id="是否正常" name="是否正常">
              <option value="正常"{" selected" if status == "正常" else ""}>正常</option>
              <option value="异常"{" selected" if status != "正常" else ""}>异常</option>
            </select>
          </div>
        </div>
        <label for="维护内容">维护内容</label>
        <textarea id="维护内容" name="维护内容">{e(data.get("维护内容", ""))}</textarea>
        <label for="异常现象">异常现象</label>
        <textarea id="异常现象" name="异常现象">{e(data.get("异常现象", ""))}</textarea>
        <label for="处理结果">处理结果</label>
        <textarea id="处理结果" name="处理结果">{e(data.get("处理结果", ""))}</textarea>
        <div class="actions">
          <button class="primary" type="submit">{e(submit_label)}</button>
          <a class="btn" href="/">返回列表</a>
        </div>
      </form>
    </section>
    """


def list_page(records, name="", day="", date_from="", date_to="", abnormal_only=False, filter_errors=None, notice=""):
    filters = {
        "name": name,
        "day": day,
        "date_from": date_from,
        "date_to": date_to,
        "abnormal_only": abnormal_only,
    }
    rows = (
        filter_records(
            records,
            name=name,
            day=day,
            date_from=date_from,
            date_to=date_to,
            abnormal_only=abnormal_only,
        )
        if not filter_errors
        else []
    )
    total = len(rows)
    abnormal = sum(1 for row in rows if row.get("是否正常") == "异常")
    export_href = "/export" + query_string(name, day, date_from, date_to, abnormal_only)
    checked = " checked" if abnormal_only else ""

    if filter_errors:
        table_html = '<p class="empty">请先改正筛选条件。</p>'
    elif not rows:
        if has_filters(filters):
            table_html = '<p class="empty">没有符合条件的记录。</p>'
        else:
            table_html = '<p class="empty">还没有记录。可以先新增一条，或确认 records.csv 是否已经生成。</p>'
    else:
        body_rows = []
        cards = []
        for row in rows:
            is_abnormal = row.get("是否正常") == "异常"
            css = ' class="abnormal"' if is_abnormal else ""
            card_css = "record-card abnormal" if is_abnormal else "record-card"
            number = row.get("编号", "")
            actions = (
                f'<a href="/edit?id={e(number)}">修改</a>'
                f'<a href="/delete?id={e(number)}">删除</a>'
            )
            body_rows.append(
                f"<tr{css}>"
                f"<td>{e(number)}</td>"
                f"<td>{e(row.get('设备名称', ''))}</td>"
                f"<td>{e(row.get('点检日期', ''))}</td>"
                f"<td>{status_tag(row.get('是否正常', ''))}</td>"
                f"<td>{e(row.get('维护内容', ''))}</td>"
                f"<td>{e(row.get('异常现象', ''))}</td>"
                f"<td>{e(row.get('处理结果', ''))}</td>"
                f'<td class="record-actions">{actions}</td></tr>'
            )
            cards.append(
                f'<article class="{card_css}">'
                f"<h3>{e(row.get('设备名称', ''))}</h3>"
                f"<p>编号 {e(number)}　{e(row.get('点检日期', ''))}　{status_tag(row.get('是否正常', ''))}</p>"
                f"<p>维护内容：{e(row.get('维护内容', '') or '（空）')}</p>"
                f"<p>异常现象：{e(row.get('异常现象', '') or '（空）')}</p>"
                f"<p>处理结果：{e(row.get('处理结果', '') or '（空）')}</p>"
                f'<p class="record-actions">{actions}</p>'
                f"</article>"
            )
        table_html = (
            '<div class="cards-mobile">'
            + "".join(cards)
            + "</div>"
            '<div class="table-wrap"><table>'
            "<thead><tr>"
            + "".join(f"<th>{e(col)}</th>" for col in FIELDS)
            + "<th>操作</th></tr></thead><tbody>"
            + "".join(body_rows)
            + "</tbody></table></div>"
        )

    body = f"""
    <section class="card">
      <h2>筛选</h2>
      {error_list(filter_errors or [])}
      <form method="get" action="/">
        <div class="row">
          <div>
            <label for="name">设备名称包含</label>
            <input id="name" name="name" type="text" value="{e(name)}" placeholder="例如：空压机">
          </div>
          <div>
            <label for="day">点检日期</label>
            <input id="day" name="day" type="date" value="{e(day)}">
          </div>
          <div>
            <label for="from">开始日期</label>
            <input id="from" name="from" type="date" value="{e(date_from)}">
          </div>
          <div>
            <label for="to">结束日期</label>
            <input id="to" name="to" type="date" value="{e(date_to)}">
          </div>
        </div>
        <div class="check-row">
          <input id="abnormal" name="abnormal" type="checkbox" value="1"{checked}>
          <label for="abnormal">只看异常</label>
        </div>
        <div class="actions">
          <button class="primary" type="submit">筛选</button>
          <a class="btn" href="/">清除筛选</a>
        </div>
      </form>
    </section>
    <section class="card">
      <div class="stats">
        <div class="stat"><span class="muted">当前条数</span><strong>{total}</strong></div>
        <div class="stat"><span class="muted">异常条数</span><strong>{abnormal}</strong></div>
      </div>
      <p class="muted">共 {total} 条，其中异常 {abnormal} 条。异常记录会用浅色标出。</p>
      <div class="actions">
        <a class="btn btn-primary" href="/add">新增记录</a>
        <a class="btn" href="{e(export_href)}">下载当前表格</a>
      </div>
    </section>
    <section class="card">
      <h2>点检记录</h2>
      {table_html}
    </section>
    """
    return page("查看记录", body, notice=notice)


def confirm_delete_page(row):
    number = row.get("编号", "")
    body = f"""
    <section class="card">
      <h2>确认删除</h2>
      <p>确定要删除下面这条记录吗？删除后不能恢复。</p>
      <p><strong>编号 {e(number)}</strong>　{e(row.get("设备名称", ""))}　{e(row.get("点检日期", ""))}</p>
      <p>是否正常：{e(row.get("是否正常", ""))}</p>
      <p>维护内容：{e(row.get("维护内容", "") or "（空）")}</p>
      <form method="post" action="/delete">
        <input type="hidden" name="编号" value="{e(number)}">
        <div class="actions">
          <button class="danger" type="submit">确认删除</button>
          <a class="btn" href="/">取消</a>
        </div>
      </form>
    </section>
    """
    return page("确认删除", body)


def not_found_page(message):
    body = f"""
    <section class="card">
      <h2>没有找到</h2>
      <p>{e(message)}</p>
      <p><a class="btn" href="/">返回列表</a></p>
    </section>
    """
    return page("没有找到", body)


def bar_html(count, maximum, abnormal=False):
    width = 0 if maximum <= 0 else int(round(100.0 * count / maximum))
    css = "bar-fill bad" if abnormal else "bar-fill"
    return (
        f'<div class="bar-track" title="{e(count)}">'
        f'<div class="{css}" style="width:{width}%"></div>'
        f"</div>"
    )


def stats_page(records, notice=""):
    stats = compute_stats(records)
    if not records:
        body = """
    <section class="card">
      <h2>统计</h2>
      <p class="empty">还没有记录，暂时不能统计。</p>
    </section>
        """
        return page("统计", body, notice=notice)

    max_device = max((row["总数"] for row in stats["devices"]), default=0)
    max_month = max((row["总数"] for row in stats["months"]), default=0)

    device_rows = []
    device_cards = []
    latest_rows = []
    for row in stats["devices"]:
        device_rows.append(
            "<tr>"
            f"<td>{e(row['设备名称'])}</td>"
            f"<td class=\"num\">{row['总数']}</td>"
            f"<td>{bar_html(row['总数'], max_device)}</td>"
            f"<td class=\"num\">{row['异常']}</td>"
            f"<td>{bar_html(row['异常'], max_device, abnormal=True)}</td>"
            f"<td>{e(row['最近日期'] or '（无）')}</td>"
            "</tr>"
        )
        device_cards.append(
            '<article class="record-card">'
            f"<h3>{e(row['设备名称'])}</h3>"
            f"<p>总数 {row['总数']}　异常 {row['异常']}</p>"
            f"<p>最近日期：{e(row['最近日期'] or '（无）')}</p>"
            f"<p>总数对比</p>{bar_html(row['总数'], max_device)}"
            f"<p>异常对比</p>{bar_html(row['异常'], max_device, abnormal=True)}"
            "</article>"
        )
        latest_rows.append(
            "<tr>"
            f"<td>{e(row['设备名称'])}</td>"
            f"<td>{e(row['最近日期'] or '（无）')}</td>"
            "</tr>"
        )

    month_rows = []
    for row in stats["months"]:
        month_rows.append(
            "<tr>"
            f"<td>{e(row['月份'])}</td>"
            f"<td class=\"num\">{row['总数']}</td>"
            f"<td>{bar_html(row['总数'], max_month)}</td>"
            f"<td class=\"num\">{row['异常']}</td>"
            f"<td>{bar_html(row['异常'], max_month, abnormal=True)}</td>"
            "</tr>"
        )

    body = f"""
    <section class="card">
      <h2>统计</h2>
      <div class="stats">
        <div class="stat"><span class="muted">全部条数</span><strong>{stats['总数']}</strong></div>
        <div class="stat"><span class="muted">异常条数</span><strong>{stats['异常']}</strong></div>
      </div>
      <p class="muted">柱条长度按当前最大次数计算，方便对比。</p>
    </section>
    <section class="card">
      <h2>按设备</h2>
      <div class="stats-cards">{''.join(device_cards)}</div>
      <div class="stats-wrap stats-device-wrap"><table class="stats-table">
        <thead><tr>
          <th>设备名称</th><th>总数</th><th>总数对比</th><th>异常</th><th>异常对比</th><th>最近日期</th>
        </tr></thead>
        <tbody>{''.join(device_rows)}</tbody>
      </table></div>
    </section>
    <section class="card">
      <h2>按月份</h2>
      <div class="stats-wrap"><table class="stats-table">
        <thead><tr>
          <th>月份</th><th>总数</th><th>总数对比</th><th>异常</th><th>异常对比</th>
        </tr></thead>
        <tbody>{''.join(month_rows)}</tbody>
      </table></div>
    </section>
    <section class="card">
      <h2>各设备最近一次点检</h2>
      <div class="stats-wrap"><table class="stats-table">
        <thead><tr><th>设备名称</th><th>最近日期</th></tr></thead>
        <tbody>{''.join(latest_rows)}</tbody>
      </table></div>
    </section>
    """
    return page("统计", body, notice=notice)


def csv_bytes(records):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(sorted_records(records))
    return buffer.getvalue().encode("utf-8-sig")


def lan_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "InspectionLog/1.0"

    def log_message(self, format, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

    def send_html(self, content, status=200):
        data = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def read_form(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        return parse_qs(raw.decode("utf-8"), keep_blank_values=True)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query, keep_blank_values=True)

        if path == "/":
            self.handle_list(query)
        elif path == "/stats":
            self.handle_stats()
        elif path == "/add":
            self.send_html(page("新增记录", record_form("/add", {"点检日期": date.today().isoformat(), "是否正常": "正常"}, [], "保存记录")))
        elif path == "/edit":
            self.handle_edit_form(first(query, "id").strip())
        elif path == "/delete":
            self.handle_delete_form(first(query, "id").strip())
        elif path == "/export":
            self.handle_export(query)
        else:
            self.send_html(not_found_page("没有这个页面。"), status=404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        form = self.read_form()
        if path == "/add":
            self.handle_add(form)
        elif path == "/edit":
            self.handle_edit(form)
        elif path == "/delete":
            self.handle_delete(form)
        else:
            self.send_html(not_found_page("没有这个页面。"), status=404)

    def handle_list(self, query):
        filters = parse_filters(query)
        notice = first(query, "msg").strip()
        with LOCK:
            records = load_records()
        self.send_html(
            list_page(
                records,
                name=filters["name"],
                day=filters["day"],
                date_from=filters["date_from"],
                date_to=filters["date_to"],
                abnormal_only=filters["abnormal_only"],
                filter_errors=filters["errors"],
                notice=notice,
            )
        )

    def handle_stats(self):
        with LOCK:
            records = load_records()
        self.send_html(stats_page(records))

    def handle_edit_form(self, number):
        if not number:
            self.send_html(not_found_page("请提供要修改的编号。"), status=400)
            return
        with LOCK:
            records = load_records()
            row = find_record(records, number)
        if row is None:
            self.send_html(not_found_page(f"没有编号为 {number} 的记录。"), status=404)
            return
        self.send_html(page("修改记录", record_form("/edit", row, [], "保存修改", number=number)))

    def handle_delete_form(self, number):
        if not number:
            self.send_html(not_found_page("请提供要删除的编号。"), status=400)
            return
        with LOCK:
            records = load_records()
            row = find_record(records, number)
        if row is None:
            self.send_html(not_found_page(f"没有编号为 {number} 的记录。"), status=404)
            return
        self.send_html(confirm_delete_page(row))

    def handle_add(self, form):
        data, errors = validate_record(form, default_day=date.today().isoformat())
        if errors:
            self.send_html(page("新增记录", record_form("/add", data, errors, "保存记录")), status=400)
            return
        with LOCK:
            records = load_records()
            data["编号"] = next_id(records)
            records.append(data)
            save_records(records)
        self.redirect("/?" + urlencode({"msg": "已保存新记录。"}))

    def handle_edit(self, form):
        number = first(form, "编号").strip()
        data, errors = validate_record(form)
        if not number:
            errors.append("缺少要修改的编号。")
        if errors:
            self.send_html(
                page("修改记录", record_form("/edit", data, errors, "保存修改", number=number)),
                status=400,
            )
            return
        with LOCK:
            records = load_records()
            row = find_record(records, number)
            if row is None:
                self.send_html(not_found_page(f"没有编号为 {number} 的记录。"), status=404)
                return
            row.update(data)
            save_records(records)
        self.redirect("/?" + urlencode({"msg": "已保存修改。"}))

    def handle_delete(self, form):
        number = first(form, "编号").strip()
        if not number:
            self.send_html(not_found_page("请提供要删除的编号。"), status=400)
            return
        with LOCK:
            records = load_records()
            row = find_record(records, number)
            if row is None:
                self.send_html(not_found_page(f"没有编号为 {number} 的记录。"), status=404)
                return
            records.remove(row)
            save_records(records)
        self.redirect("/?" + urlencode({"msg": "已删除记录。"}))

    def handle_export(self, query):
        filters = parse_filters(query)
        if filters["errors"]:
            self.send_html(
                list_page(
                    [],
                    name=filters["name"],
                    day=filters["day"],
                    date_from=filters["date_from"],
                    date_to=filters["date_to"],
                    abnormal_only=filters["abnormal_only"],
                    filter_errors=filters["errors"],
                ),
                status=400,
            )
            return
        with LOCK:
            records = load_records()
        payload = csv_bytes(
            filter_records(
                records,
                name=filters["name"],
                day=filters["day"],
                date_from=filters["date_from"],
                date_to=filters["date_to"],
                abnormal_only=filters["abnormal_only"],
            )
        )
        filename = "records.csv"
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="启动设备点检记录网页版")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="监听端口，默认 8000")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.port < 1 or args.port > 65535:
        print("端口必须在 1 到 65535 之间。")
        return 1
    if not os.path.exists(resolve_data_file()):
        print("还没有 records.csv，打开网页后可以先新增记录。")
    server = ThreadingHTTPServer((HOST, args.port), Handler)
    local = f"http://127.0.0.1:{args.port}"
    lan = f"http://{lan_ip()}:{args.port}"
    print("设备点检记录网页版已启动。")
    print(f"本机请打开：{local}")
    print(f"同一 Wi-Fi 下的手机请打开：{lan}")
    print("按 Ctrl+C 停止。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
