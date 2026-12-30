# livestream-review-kit

**EN** — A tiny, local-only tool for livestream hosts: type one row per
session into a CSV (viewers, orders, revenue…), and get a clear Markdown
review report with conversion rate, orders/revenue per 1,000 viewers,
average order value, a comparison against the previous session and the
recent average, and plain-language insights.

No scraping, no platform login, no third-party dependencies — just Python 3
standard library. Your data never leaves your computer.

**中文** — 给直播主播用的小工具：把每场直播的数据手动记进一个 CSV
（观看人数、成交单数、成交金额等），一键生成清晰的 Markdown 复盘报告：
转化率、千次观看成交单/成交额、客单价、与上一场和近几场均值的对比，
还有大白话的观察建议。

不抓取任何平台数据、不登录账号、零第三方依赖，只用 Python 3 标准库，
数据只留在你自己电脑上。

## Quick start 快速开始

```bash
git clone https://github.com/wangleo777777/livestream-review-kit.git
cd livestream-review-kit

# try the bundled fictional sample data 先用虚构示例数据试一下
python3 livestream_review.py examples/sample_sessions.csv

# your own data, saved to a file 用自己的数据并存成文件
python3 livestream_review.py my_sessions.csv -o report.md
```

Requires Python 3.10+. Nothing to install.
需要 Python 3.10 以上，无需安装任何依赖。

## CSV format 数据格式

One row per session. Required columns / 必填列：

| Column 列名 | Meaning 含义 |
|---|---|
| `date` | Session date, e.g. `2026-12-25` 场次日期 |
| `viewers` | Total viewers 观看人数 |
| `orders` | Orders 成交单数 |
| `revenue` | Revenue 成交金额 |

Optional columns / 可选列： `avg_watch_seconds` 平均停留秒数，
`duration_minutes` 直播时长分钟， `peak_viewers` 最高在线，
`new_followers` 新增关注。

```csv
date,viewers,orders,revenue,avg_watch_seconds,duration_minutes
2026-12-20,3200,96,8640,78,180
2026-12-21,4100,141,12690,92,195
```

## What the report contains 报告包含什么

- **Latest session 最新一场** — all key metrics in one table 一张表看全关键指标
- **Comparison 对比** — latest vs previous session and vs the recent
  (up to 5) session average, with ▲/▼ percent changes
  与上一场、近几场均值对比，带涨跌百分比
- **All sessions 全部场次** — every session at a glance 所有场次一目了然
- **Insights 观察与建议** — honest, rule-based observations
  (e.g. "traffic grew but conversion fell") 大白话的规则型观察建议

## Tests 测试

```bash
python3 -m unittest discover -s tests -v
```

## Privacy 隐私

This tool only reads the CSV file you give it. It makes no network requests
and contains no tracking. Sample data in `examples/` is fictional.
本工具只读取你提供的 CSV，不联网、无追踪；示例数据为虚构数字。

## License 许可证

MIT — see [LICENSE](LICENSE).
