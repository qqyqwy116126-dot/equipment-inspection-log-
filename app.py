#!/usr/bin/env python3
"""设备点检记录：登记、查看、按日期或设备查找、修改、删除、统计和导出日常维护记录。"""

import csv
import os
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "records.csv")
FIELDS = ["编号", "设备名称", "点检日期", "是否正常", "维护内容", "异常现象", "处理结果"]


def resolve_data_file(path=None):
    if path:
        return path
    env_path = os.environ.get("INSPECTION_RECORDS", "").strip()
    if env_path:
        return env_path
    return DATA_FILE


def load_records(path=None):
    data_file = resolve_data_file(path)
    if not os.path.exists(data_file):
        return []
    with open(data_file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    records = []
    for i, row in enumerate(rows, start=1):
        item = {key: (row.get(key) or "").strip() for key in FIELDS}
        if not item["编号"]:
            item["编号"] = str(i)
        records.append(item)
    return records


def save_records(records, path=None):
    data_file = resolve_data_file(path)
    with open(data_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)


def ask(prompt, default=""):
    value = input(prompt).strip()
    return value if value else default


def parse_day(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        return None


def ask_day(prompt, default):
    while True:
        raw = ask(prompt, default)
        day = parse_day(raw)
        if day:
            return day
        print("日期格式不对，请写成 2026-12-30 这样。")


def ask_status(default="正常"):
    while True:
        status = ask(f"是否正常（正常/异常，直接回车算{default}）：", default)
        if status in ("正常", "异常"):
            return status
        print("只能填「正常」或「异常」。")


def next_id(records):
    ids = []
    for row in records:
        try:
            ids.append(int(row.get("编号", "0")))
        except ValueError:
            pass
    return str(max(ids, default=0) + 1)


def fill_details(status, current=None):
    current = current or {}
    work = ask(
        f"维护内容（这次做了什么，直接回车保留「{current.get('维护内容', '')}」）：",
        current.get("维护内容", ""),
    )
    issue = current.get("异常现象", "")
    result = current.get("处理结果", "")
    if status == "异常":
        issue = ask(
            f"异常现象（直接回车保留「{issue}」）：",
            issue,
        )
        result = ask(
            f"处理结果（直接回车保留「{result}」）：",
            result,
        )
    else:
        issue = ""
        result = ask(
            f"处理结果（没有可直接回车，直接回车保留「{result}」）：",
            result,
        )
    return work, issue, result


def add_record(records):
    name = ask("设备名称：")
    if not name:
        print("设备名称不能为空。")
        return
    today = date.today().isoformat()
    day = ask_day(f"点检日期（直接回车用今天 {today}）：", today)
    status = ask_status("正常")
    work, issue, result = fill_details(status)
    records.append({
        "编号": next_id(records),
        "设备名称": name,
        "点检日期": day,
        "是否正常": status,
        "维护内容": work,
        "异常现象": issue,
        "处理结果": result,
    })
    save_records(records)
    print("已保存。")


def sorted_records(records):
    def key(row):
        return (row.get("点检日期", ""), int(row["编号"]) if str(row.get("编号", "")).isdigit() else 0)
    return sorted(records, key=key)


def filter_records(records, name="", day="", date_from="", date_to="", abnormal_only=False):
    rows = records
    if name:
        rows = [row for row in rows if name in row.get("设备名称", "")]
    if day:
        rows = [row for row in rows if row.get("点检日期") == day]
    if date_from:
        rows = [row for row in rows if row.get("点检日期", "") >= date_from]
    if date_to:
        rows = [row for row in rows if row.get("点检日期", "") <= date_to]
    if abnormal_only:
        rows = [row for row in rows if row.get("是否正常") == "异常"]
    return sorted_records(rows)


def compute_stats(records):
    devices = {}
    months = {}
    abnormal_total = 0
    for row in records:
        name = row.get("设备名称") or "（未填写）"
        day = row.get("点检日期") or ""
        is_abnormal = row.get("是否正常") == "异常"
        if is_abnormal:
            abnormal_total += 1

        device = devices.setdefault(name, {"设备名称": name, "总数": 0, "异常": 0, "最近日期": ""})
        device["总数"] += 1
        if is_abnormal:
            device["异常"] += 1
        parsed = parse_day(day) if day else None
        if parsed and (not device["最近日期"] or parsed > device["最近日期"]):
            device["最近日期"] = parsed

        month_key = parsed[:7] if parsed else "（日期无效）"
        month = months.setdefault(month_key, {"月份": month_key, "总数": 0, "异常": 0})
        month["总数"] += 1
        if is_abnormal:
            month["异常"] += 1

    return {
        "总数": len(records),
        "异常": abnormal_total,
        "devices": sorted(devices.values(), key=lambda item: item["设备名称"]),
        "months": sorted(months.values(), key=lambda item: item["月份"]),
    }


def show_records(records):
    rows = sorted_records(records)
    if not rows:
        print("没有记录。")
        return
    print(" | ".join(FIELDS))
    for row in rows:
        print(" | ".join(row.get(key, "") for key in FIELDS))
    abnormal = sum(1 for row in rows if row.get("是否正常") == "异常")
    print(f"共 {len(rows)} 条，其中异常 {abnormal} 条。")


def show_abnormal(records):
    print("只看异常记录：")
    show_records(filter_records(records, abnormal_only=True))


def show_stats(records):
    stats = compute_stats(records)
    if not records:
        print("没有记录。")
        return
    print(f"共 {stats['总数']} 条，其中异常 {stats['异常']} 条。")
    print()
    print("按设备统计")
    print("设备名称 | 总数 | 异常 | 最近日期")
    for row in stats["devices"]:
        print(f"{row['设备名称']} | {row['总数']} | {row['异常']} | {row['最近日期'] or '（无）'}")
    print()
    print("按月份统计")
    print("月份 | 总数 | 异常")
    for row in stats["months"]:
        print(f"{row['月份']} | {row['总数']} | {row['异常']}")
    print()
    print("各设备最近一次点检")
    for row in stats["devices"]:
        print(f"{row['设备名称']}：{row['最近日期'] or '（无）'}")


def find_by_name(records):
    keyword = ask("设备名称包含：")
    if not keyword:
        print("没有输入设备名称。")
        return
    show_records(filter_records(records, name=keyword))


def find_by_day(records):
    today = date.today().isoformat()
    day = ask_day(f"要查哪一天（直接回车用今天 {today}）：", today)
    matched = filter_records(records, day=day)
    print(f"{day} 的记录：")
    show_records(matched)


def find_record(records, number):
    for row in records:
        if row.get("编号") == number:
            return row
    return None


def edit_record(records):
    if not records:
        print("没有记录。")
        return
    show_records(records)
    number = ask("要修改的编号：")
    row = find_record(records, number)
    if row is None:
        print("没有这个编号。")
        return
    name = ask(f"设备名称（直接回车保留「{row['设备名称']}」）：", row["设备名称"])
    day = ask_day(f"点检日期（直接回车保留 {row['点检日期']}）：", row["点检日期"])
    status = ask_status(row.get("是否正常") or "正常")
    work, issue, result = fill_details(status, row)
    row["设备名称"] = name
    row["点检日期"] = day
    row["是否正常"] = status
    row["维护内容"] = work
    row["异常现象"] = issue
    row["处理结果"] = result
    save_records(records)
    print("已修改。")


def delete_record(records):
    if not records:
        print("没有记录。")
        return
    show_records(records)
    number = ask("要删除的编号：")
    row = find_record(records, number)
    if row is None:
        print("没有这个编号。")
        return
    confirm = ask(f"确认删除编号 {number}（{row['设备名称']}，{row['点检日期']}）？输入 y 确认：")
    if confirm.lower() != "y":
        print("已取消。")
        return
    records.remove(row)
    save_records(records)
    print("已删除。")


def export_records(records):
    target = ask("导出文件名（直接回车用 export.csv）：", "export.csv")
    if not target.lower().endswith(".csv"):
        target += ".csv"
    data_file = resolve_data_file()
    path = target if os.path.isabs(target) else os.path.join(os.path.dirname(os.path.abspath(data_file)), target)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted_records(records))
    print(f"已导出到 {path}")


def main():
    records = load_records()
    while True:
        print()
        print("设备点检记录")
        print("1. 新增记录")
        print("2. 查看全部")
        print("3. 只看异常")
        print("4. 按设备名称查找")
        print("5. 按日期查找")
        print("6. 修改记录")
        print("7. 删除记录")
        print("8. 导出表格")
        print("9. 统计")
        print("10. 退出")
        choice = input("请选择：").strip()
        if choice == "1":
            add_record(records)
        elif choice == "2":
            show_records(records)
        elif choice == "3":
            show_abnormal(records)
        elif choice == "4":
            find_by_name(records)
        elif choice == "5":
            find_by_day(records)
        elif choice == "6":
            edit_record(records)
        elif choice == "7":
            delete_record(records)
        elif choice == "8":
            export_records(records)
        elif choice == "9":
            show_stats(records)
        elif choice == "10":
            print("已退出。")
            break
        else:
            print("请输入 1 到 10。")


if __name__ == "__main__":
    main()
