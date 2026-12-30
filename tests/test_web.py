#!/usr/bin/env python3
"""网页处理函数测试：在空闲端口启动真实 HTTP 服务。"""

import csv
import io
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import app
import web


def sample_records():
    return [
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
            "设备名称": "冷却水泵",
            "点检日期": "2026-12-27",
            "是否正常": "正常",
            "维护内容": "检查管路",
            "异常现象": "",
            "处理结果": "",
        },
    ]


class WebHandlerTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmpdir.name, "records.csv")
        self._old_env = os.environ.get("INSPECTION_RECORDS")
        os.environ["INSPECTION_RECORDS"] = self.path
        app.save_records(sample_records())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        if self._old_env is None:
            os.environ.pop("INSPECTION_RECORDS", None)
        else:
            os.environ["INSPECTION_RECORDS"] = self._old_env
        self.tmpdir.cleanup()

    def get(self, path):
        with urlopen(self.base + path, timeout=5) as resp:
            return resp.status, resp.read(), dict(resp.headers)

    def post(self, path, data):
        body = urlencode(data).encode("utf-8")
        req = Request(self.base + path, data=body, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        with urlopen(req, timeout=5) as resp:
            return resp.status, resp.read(), dict(resp.headers)

    def test_list_page_shows_records(self):
        status, body, _ = self.get("/")
        html = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("空压机1号", html)
        self.assertIn("包装机2号", html)
        self.assertIn("只看异常", html)
        self.assertIn("开始日期", html)

    def test_add_edit_delete_round_trip(self):
        status, body, _ = self.post("/add", {
            "设备名称": "输送带A线",
            "点检日期": "2026-12-29",
            "是否正常": "正常",
            "维护内容": "清理碎屑",
            "异常现象": "",
            "处理结果": "",
        })
        self.assertEqual(status, 200)
        self.assertIn("已保存新记录。", body.decode("utf-8"))
        records = app.load_records()
        self.assertEqual(len(records), 4)
        added = app.find_record(records, "4")
        self.assertIsNotNone(added)
        self.assertEqual(added["设备名称"], "输送带A线")

        status, body, _ = self.post("/edit", {
            "编号": "4",
            "设备名称": "输送带A线",
            "点检日期": "2026-12-29",
            "是否正常": "异常",
            "维护内容": "清理碎屑",
            "异常现象": "皮带跑偏",
            "处理结果": "调整张紧",
        })
        self.assertEqual(status, 200)
        self.assertIn("已保存修改。", body.decode("utf-8"))
        edited = app.find_record(app.load_records(), "4")
        self.assertEqual(edited["是否正常"], "异常")
        self.assertEqual(edited["异常现象"], "皮带跑偏")

        status, body, _ = self.post("/delete", {"编号": "4"})
        self.assertEqual(status, 200)
        self.assertIn("已删除记录。", body.decode("utf-8"))
        self.assertIsNone(app.find_record(app.load_records(), "4"))
        self.assertEqual(len(app.load_records()), 3)

    def test_filter_name_day_range_and_abnormal(self):
        _, body, _ = self.get("/?" + urlencode({"name": "包装机"}))
        html = body.decode("utf-8")
        self.assertIn("包装机2号", html)
        self.assertNotIn("空压机1号", html)

        _, body, _ = self.get("/?day=2026-12-24")
        html = body.decode("utf-8")
        self.assertIn("空压机1号", html)
        self.assertNotIn("包装机2号", html)

        _, body, _ = self.get("/?from=2026-12-26&to=2026-12-27")
        html = body.decode("utf-8")
        self.assertIn("包装机2号", html)
        self.assertIn("冷却水泵", html)
        self.assertNotIn("空压机1号", html)

        _, body, _ = self.get("/?abnormal=1")
        html = body.decode("utf-8")
        self.assertIn("包装机2号", html)
        self.assertNotIn("空压机1号", html)
        self.assertNotIn("冷却水泵", html)

        _, body, _ = self.get("/?" + urlencode({"name": "机", "from": "2026-12-26", "to": "2026-12-27", "abnormal": "1"}))
        html = body.decode("utf-8")
        self.assertIn("包装机2号", html)
        self.assertNotIn("冷却水泵", html)
        self.assertNotIn("空压机1号", html)

    def test_invalid_date_filter_shows_error(self):
        _, body, _ = self.get("/?from=2026-13-01")
        html = body.decode("utf-8")
        self.assertIn("开始日期必须写成 2026-12-30 这样的格式。", html)

        _, body, _ = self.get("/?from=2026-12-28&to=2026-12-20")
        html = body.decode("utf-8")
        self.assertIn("开始日期不能晚于结束日期。", html)

    def test_stats_page_shows_tables(self):
        status, body, _ = self.get("/stats")
        html = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("按设备", html)
        self.assertIn("按月份", html)
        self.assertIn("各设备最近一次点检", html)
        self.assertIn("空压机1号", html)
        self.assertIn("2026-12", html)
        self.assertIn("2026-12-26", html)
        self.assertIn("bar-fill", html)

    def test_export_respects_filters(self):
        status, body, headers = self.get("/export?abnormal=1")
        self.assertEqual(status, 200)
        self.assertIn("text/csv", headers.get("Content-Type", ""))
        self.assertTrue(body.startswith(b"\xef\xbb\xbf"))
        text = body.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["设备名称"], "包装机2号")
        self.assertEqual(rows[0]["是否正常"], "异常")

        _, body, _ = self.get("/export?from=2026-12-26&to=2026-12-27")
        rows = list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
        self.assertEqual([row["编号"] for row in rows], ["2", "3"])

    def test_html_escaping_on_list_and_forms(self):
        payload = '<script>alert("xss")</script>&"\''
        self.post("/add", {
            "设备名称": payload,
            "点检日期": "2026-12-30",
            "是否正常": "异常",
            "维护内容": payload,
            "异常现象": payload,
            "处理结果": payload,
        })
        _, body, _ = self.get("/")
        html = body.decode("utf-8")
        self.assertNotIn(payload, html)
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;&amp;&quot;&#x27;", html)

        _, body, _ = self.get("/edit?id=4")
        html = body.decode("utf-8")
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

        _, body, _ = self.get("/stats")
        html = body.decode("utf-8")
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

    def test_add_rejects_invalid_date(self):
        try:
            self.post("/add", {
                "设备名称": "测试设备",
                "点检日期": "2026-02-30",
                "是否正常": "正常",
                "维护内容": "",
                "异常现象": "",
                "处理结果": "",
            })
            self.fail("invalid date should return 400")
        except HTTPError as err:
            self.assertEqual(err.code, 400)
            html = err.read().decode("utf-8")
            self.assertIn("点检日期必须写成 2026-12-30 这样的格式。", html)
        self.assertEqual(len(app.load_records()), 3)


if __name__ == "__main__":
    unittest.main()
