# 设备点检记录

[![test](https://github.com/qqyqwy116126-dot/equipment-inspection-log-/actions/workflows/test.yml/badge.svg)](https://github.com/qqyqwy116126-dot/equipment-inspection-log-/actions/workflows/test.yml)

一个在命令行里使用的日常设备维护记录表，也可以用浏览器打开网页版。

检查完设备后，把当天做了什么记下来。之后可以按日期查看某一天维护了哪些设备，也可以按设备名称查看这台设备的历史记录。

## 截图

以下使用示例记录展示电脑和手机上的网页界面。

**电脑端**

![设备点检记录：电脑端网页](docs/web-desktop.png)

**手机端**

<img src="docs/web-mobile.png" alt="设备点检记录：手机端网页" width="300">

## 能做什么

- 新增记录：设备名称、点检日期、是否正常、维护内容、异常现象、处理结果
- 查看全部记录，按日期排列
- 只看异常记录
- 按设备名称查找
- 按日期查找，看某一天干了什么
- 按编号修改记录
- 按编号删除记录，删除前会再确认一次
- 导出成 CSV，用 Excel 可以直接打开
- 统计：每台设备的次数和异常次数、每个月（`YYYY-MM`）的次数和异常次数、每台设备最近一次点检日期
- 记录保存在本地的 `records.csv`，关掉程序后再打开还在

日期请写成 `2026-12-30` 这种格式。直接回车时，日期默认用当天。

命令行菜单：

1. 新增记录
2. 查看全部
3. 只看异常
4. 按设备名称查找
5. 按日期查找
6. 修改记录
7. 删除记录
8. 导出表格
9. 统计
10. 退出

命令行的「导出表格」会导出全部记录。网页下载会带上当前筛选条件。

## 怎么运行

需要 Python 3，不用安装额外的库。

```bash
python app.py
```

按提示输入 1 到 10 即可。

## 网页版

网页版和命令行共用同一份 `records.csv`，列也一样。在网页里新增的记录，用 `python app.py` 也能看到；反过来也一样。

在程序所在文件夹运行：

```bash
python web.py
```

默认监听本机所有网卡的 8000 端口。启动后会打印本机地址，例如：

```text
本机请打开：http://127.0.0.1:8000
同一 Wi-Fi 下的手机请打开：http://192.168.1.8:8000
```

电脑浏览器打开 `http://127.0.0.1:8000` 即可。如果 8000 端口被占用，可以换一个端口：

```bash
python web.py --port 8080
```

### 用手机打开

1. 电脑和手机连到同一个 Wi-Fi。
2. 在电脑上运行 `python web.py`，不要关掉这个窗口。
3. 看程序打印的“同一 Wi-Fi 下的手机请打开”那一行，把这个地址发到手机浏览器里打开。
4. 如果打不开，检查电脑防火墙是否拦截了 Python，或确认手机没有用流量、没有连到访客网络。

网页里可以查看全部记录、按设备名称、某一天、开始/结束日期筛选，也可以勾选「只看异常」。这些条件可以一起用。还可以新增、修改、删除，打开「统计」页查看各设备和各月份的次数，并用简单柱条对比。下载当前表格时会按正在使用的筛选导出。下载的 CSV 带有 UTF-8 BOM，用 Excel 打开中文不会乱码。

## 测试

在程序所在文件夹运行：

```bash
python -m unittest
```

测试会使用临时目录里的 `records.csv`，不会改你平时用的记录文件。GitHub Actions 会用 Python 3.9 和 3.12 自动跑同一套测试。Python 3.9 在 Ubuntu 24.04 上运行，因为当前的 `ubuntu-latest`（Ubuntu 26.04）没有 3.9 安装包。

## 文件

- `app.py`：命令行程序
- `web.py`：网页版程序
- `tests/`：单元测试
- `records.csv`：点检记录，第一次保存时自动生成
- `LICENSE`：MIT 许可证

## English

This is a small equipment inspection log for daily maintenance notes. It runs as a command-line menu and as a local web page, using only the Python 3 standard library. Records stay in `records.csv` with the same columns in both interfaces. You can filter abnormal items, view per-device and per-month statistics, and export a CSV that Excel can open. Run `python -m unittest` to execute the tests.
