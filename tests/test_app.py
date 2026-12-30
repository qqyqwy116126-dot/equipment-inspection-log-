#!/usr/bin/env python3
"""命令行程序的数据读写、日期校验、筛选和统计测试。"""

import csv
import os
import tempfile
import unittest
from unittest import mock

import app


SAMPLE = [
    {
        "编号": "1",
        "设备名称": "空压机1号",
        "点检日期": "2026-12-24",
        "是否正常": "正常",
        "维护内容": "检查油位",
        "异常现象": "",
        "处理结果": "",
    },
    {
        "编号": "2",
        "设备名称": "包装机2号",
        "点检日期": "2026-12-26",
        "是否正常": "异常",
        "维护内容": "检查封口",
        "异常现象": "封口不严",
        "处理结果": "更换胶条",
    },
    {
        "编号": "3",
        "设备名称": "空压机1号",
        "点检日期": "2026-12-30",
        "是否正常": "异常",
        "维护内容": "检查排水",
        "异常现象": "排水阀漏气",
        "处理结果": "更换密封圈",
    },
    {
        "编号": "4",
        "设备名称": "冷却水泵",
        "点检日期": "2026-11-02",
        "是否正常": "正常",
        "维护内容": "检查管路",
        "异常现象": "",
        "处理结果": "",
    },
]


class DataFileTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmpdir.name, "records.csv")
        self.env_patch = mock.patch.dict(os.environ, {"INSPECTION_RECORDS": self.path}, clear=False)
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        self.tmpdir.cleanup()

    def test_default_data_file_stays_next_to_app(self):
        expected = os.path.join(os.path.dirname(os.path.abspath(app.__file__)), "records.csv")
        self.assertEqual(app.DATA_FILE, expected)
        with mock.patch.dict(os.environ, {"INSPECTION_RECORDS": ""}, clear=False):
            os.environ.pop("INSPECTION_RECORDS", None)
            self.assertEqual(app.resolve_data_file(), expected)

    def test_load_missing_file_returns_empty(self):
        self.assertEqual(app.load_records(), [])
        self.assertEqual(app.load_records(self.path), [])

    def test_save_and_load_round_trip_keeps_bom_and_columns(self):
        app.save_records(SAMPLE)
        with open(self.path, "rb") as f:
            raw = f.read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        loaded = app.load_records()
        self.assertEqual(loaded, SAMPLE)
        with open(self.path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, app.FIELDS)

    def test_function_arg_overrides_env_path(self):
        other = os.path.join(self.tmpdir.name, "other.csv")
        app.save_records(SAMPLE[:1], path=other)
        self.assertEqual(app.load_records(other), SAMPLE[:1])
        self.assertEqual(app.load_records(), [])


class DateValidationTests(unittest.TestCase):
    def test_parse_day_accepts_iso_date(self):
        self.assertEqual(app.parse_day("2026-12-30"), "2026-12-30")
        self.assertEqual(app.parse_day("2026-01-02"), "2026-01-02")

    def test_parse_day_rejects_invalid_text(self):
        self.assertIsNone(app.parse_day("2026/12/30"))
        self.assertIsNone(app.parse_day("2026-13-01"))
        self.assertIsNone(app.parse_day("2026-02-30"))
        self.assertIsNone(app.parse_day("30-12-2026"))
        self.assertIsNone(app.parse_day(""))
        self.assertIsNone(app.parse_day(None))


class FilterTests(unittest.TestCase):
    def test_filter_by_name_substring(self):
        rows = app.filter_records(SAMPLE, name="空压机")
        self.assertEqual([row["编号"] for row in rows], ["1", "3"])

    def test_filter_by_exact_day(self):
        rows = app.filter_records(SAMPLE, day="2026-12-26")
        self.assertEqual([row["编号"] for row in rows], ["2"])

    def test_filter_abnormal_only(self):
        rows = app.filter_records(SAMPLE, abnormal_only=True)
        self.assertEqual([row["编号"] for row in rows], ["2", "3"])
        self.assertTrue(all(row["是否正常"] == "异常" for row in rows))

    def test_filter_date_range_inclusive(self):
        rows = app.filter_records(SAMPLE, date_from="2026-12-24", date_to="2026-12-26")
        self.assertEqual([row["编号"] for row in rows], ["1", "2"])

    def test_filters_combine(self):
        rows = app.filter_records(
            SAMPLE,
            name="空压机",
            date_from="2026-12-01",
            date_to="2026-12-31",
            abnormal_only=True,
        )
        self.assertEqual([row["编号"] for row in rows], ["3"])


class StatsTests(unittest.TestCase):
    def test_empty_stats(self):
        stats = app.compute_stats([])
        self.assertEqual(stats["总数"], 0)
        self.assertEqual(stats["异常"], 0)
        self.assertEqual(stats["devices"], [])
        self.assertEqual(stats["months"], [])

    def test_device_month_and_latest_date(self):
        stats = app.compute_stats(SAMPLE)
        self.assertEqual(stats["总数"], 4)
        self.assertEqual(stats["异常"], 2)

        devices = {row["设备名称"]: row for row in stats["devices"]}
        self.assertEqual(devices["空压机1号"]["总数"], 2)
        self.assertEqual(devices["空压机1号"]["异常"], 1)
        self.assertEqual(devices["空压机1号"]["最近日期"], "2026-12-30")
        self.assertEqual(devices["包装机2号"]["总数"], 1)
        self.assertEqual(devices["包装机2号"]["异常"], 1)
        self.assertEqual(devices["包装机2号"]["最近日期"], "2026-12-26")
        self.assertEqual(devices["冷却水泵"]["异常"], 0)
        self.assertEqual(devices["冷却水泵"]["最近日期"], "2026-11-02")

        months = {row["月份"]: row for row in stats["months"]}
        self.assertEqual(months["2026-11"]["总数"], 1)
        self.assertEqual(months["2026-11"]["异常"], 0)
        self.assertEqual(months["2026-12"]["总数"], 3)
        self.assertEqual(months["2026-12"]["异常"], 2)


if __name__ == "__main__":
    unittest.main()
