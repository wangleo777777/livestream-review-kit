#!/usr/bin/env python3
"""livestream-review-kit: turn hand-entered livestream session data into a
clear Markdown review report.

Pure local tool. It never scrapes any platform and never logs into an
account: you type (or export) one row per session into a CSV file, and this
script computes the metrics, compares the latest session with the previous
ones, and writes a report you can read at a glance.

CSV columns
-----------
Required: date, viewers, orders, revenue
Optional: avg_watch_seconds, duration_minutes, peak_viewers, new_followers

Example:
    date,viewers,orders,revenue,avg_watch_seconds,duration_minutes
    2026-12-20,3200,96,8640,78,180
    2026-12-21,4100,141,12690,92,195
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_COLUMNS = ("date", "viewers", "orders", "revenue")
OPTIONAL_COLUMNS = (
    "avg_watch_seconds",
    "duration_minutes",
    "peak_viewers",
    "new_followers",
)


@dataclass
class Session:
    """One livestream session, as entered by hand."""

    date: str
    viewers: float
    orders: float
    revenue: float
    avg_watch_seconds: float | None = None
    duration_minutes: float | None = None
    peak_viewers: float | None = None
    new_followers: float | None = None
    extra: dict = field(default_factory=dict)

    # ---- derived metrics -------------------------------------------------
    @property
    def conversion_rate(self) -> float:
        """Orders per viewer, as a fraction (0.03 == 3%)."""
        return self.orders / self.viewers if self.viewers else 0.0

    @property
    def orders_per_1000_viewers(self) -> float:
        """Orders generated per 1,000 viewers."""
        return self.orders / self.viewers * 1000 if self.viewers else 0.0

    @property
    def revenue_per_1000_viewers(self) -> float:
        """Revenue per 1,000 viewers (the classic 'GPM' style metric)."""
        return self.revenue / self.viewers * 1000 if self.viewers else 0.0

    @property
    def avg_order_value(self) -> float:
        """Average revenue per order."""
        return self.revenue / self.orders if self.orders else 0.0

    @property
    def revenue_per_viewer(self) -> float:
        return self.revenue / self.viewers if self.viewers else 0.0


def _to_float(value: str | None, *, column: str, row_number: int) -> float:
    try:
        return float(str(value).replace(",", "").replace("¥", "").strip())
    except (TypeError, ValueError):
        raise ValueError(
            f"row {row_number}: column '{column}' is not a number: {value!r}"
        ) from None


def parse_sessions(csv_path: str | Path) -> list[Session]:
    """Read sessions from a CSV file, oldest first (sorted by date)."""
    path = Path(csv_path)
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("CSV file is empty (no header row)")
        headers = [h.strip() for h in reader.fieldnames]
        missing = [c for c in REQUIRED_COLUMNS if c not in headers]
        if missing:
            raise ValueError(
                "CSV is missing required column(s): " + ", ".join(missing)
            )
        sessions: list[Session] = []
        for index, raw in enumerate(reader, start=2):  # row 1 is the header
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if not any(row.values()):
                continue  # skip blank lines
            kwargs: dict = {}
            for column in OPTIONAL_COLUMNS:
                if row.get(column):
                    kwargs[column] = _to_float(
                        row[column], column=column, row_number=index
                    )
            sessions.append(
                Session(
                    date=row["date"],
                    viewers=_to_float(row["viewers"], column="viewers", row_number=index),
                    orders=_to_float(row["orders"], column="orders", row_number=index),
                    revenue=_to_float(row["revenue"], column="revenue", row_number=index),
                    **kwargs,
                )
            )
    if not sessions:
        raise ValueError("CSV contains no session rows")
    sessions.sort(key=lambda s: s.date)
    return sessions


def percent_change(current: float, baseline: float) -> float | None:
    """Relative change in percent; None when the baseline is zero."""
    if baseline == 0:
        return None
    return (current - baseline) / baseline * 100


def average_session(sessions: list[Session]) -> Session:
    """Field-wise average of several sessions (date label 'average')."""
    if not sessions:
        raise ValueError("cannot average zero sessions")
    n = len(sessions)

    def avg(attr: str) -> float | None:
        values = [getattr(s, attr) for s in sessions if getattr(s, attr) is not None]
        return sum(values) / len(values) if values else None

    return Session(
        date="average",
        viewers=sum(s.viewers for s in sessions) / n,
        orders=sum(s.orders for s in sessions) / n,
        revenue=sum(s.revenue for s in sessions) / n,
        avg_watch_seconds=avg("avg_watch_seconds"),
        duration_minutes=avg("duration_minutes"),
        peak_viewers=avg("peak_viewers"),
        new_followers=avg("new_followers"),
    )


# --------------------------------------------------------------------------
# Report rendering
# --------------------------------------------------------------------------

def _fmt_number(value: float) -> str:
    if value == int(value):
        return f"{int(value):,}"
    return f"{value:,.2f}"


def _fmt_money(value: float) -> str:
    return f"{value:,.2f}"


def _fmt_delta(current: float, baseline: float) -> str:
    change = percent_change(current, baseline)
    if change is None:
        return "—"
    arrow = "▲" if change > 0 else ("▼" if change < 0 else "■")
    return f"{arrow} {change:+.1f}%"


METRIC_ROWS = [
    ("Viewers 观看人数", lambda s: s.viewers, _fmt_number),
    ("Orders 成交单数", lambda s: s.orders, _fmt_number),
    ("Revenue 成交金额", lambda s: s.revenue, _fmt_money),
    ("Conversion rate 转化率", lambda s: s.conversion_rate * 100, lambda v: f"{v:.2f}%"),
    ("Orders / 1k viewers 千次观看成交单", lambda s: s.orders_per_1000_viewers, lambda v: f"{v:.1f}"),
    ("Revenue / 1k viewers 千次观看成交额", lambda s: s.revenue_per_1000_viewers, _fmt_money),
    ("Avg order value 客单价", lambda s: s.avg_order_value, _fmt_money),
]


def build_insights(sessions: list[Session]) -> list[str]:
    """Simple, honest observations comparing the latest session to history."""
    insights: list[str] = []
    if len(sessions) < 2:
        insights.append(
            "Only one session so far — add more rows to unlock comparisons. "
            "目前只有一场数据，多记几场就能开始对比。"
        )
        return insights

    latest, previous = sessions[-1], sessions[-2]
    history = sessions[:-1][-5:]  # up to 5 sessions before the latest
    baseline = average_session(history)

    conv = percent_change(latest.conversion_rate, baseline.conversion_rate)
    if conv is not None:
        if conv >= 10:
            insights.append(
                f"Conversion is up {conv:.1f}% vs the recent average — "
                "whatever changed (script, offer, outfit, timing), write it down and repeat it. "
                "转化率明显高于近几场均值，把这次的做法记下来复用。"
            )
        elif conv <= -10:
            insights.append(
                f"Conversion is down {abs(conv):.1f}% vs the recent average — "
                "check price, stock, script pacing and the first-3-seconds hook. "
                "转化率低于近几场均值，检查价格、库存、话术节奏和开场钩子。"
            )

    viewers_change = percent_change(latest.viewers, baseline.viewers)
    if viewers_change is not None and viewers_change >= 20 and (conv or 0) < 0:
        insights.append(
            "Traffic grew but conversion fell — new viewers are not being "
            "caught. Tighten the opening and repeat the core selling point more often. "
            "流量涨了但转化掉了，新观众没接住，开场和核心卖点要更密。"
        )
    if viewers_change is not None and viewers_change <= -20:
        insights.append(
            "Viewers dropped sharply vs the recent average — check posting "
            "time, cover/title and whether a competing event split the audience. "
            "观看人数明显下滑，看看开播时间、封面标题和同行活动。"
        )

    if latest.avg_watch_seconds and baseline.avg_watch_seconds:
        watch = percent_change(latest.avg_watch_seconds, baseline.avg_watch_seconds)
        if watch is not None and watch <= -15:
            insights.append(
                "Average watch time fell — viewers leave earlier. Move the "
                "best demo/offer earlier in the session. "
                "平均停留变短，观众走得早，把最好的演示和福利往前挪。"
            )
        elif watch is not None and watch >= 15:
            insights.append(
                "Average watch time rose — the content holds people longer. "
                "平均停留变长，内容更能留住人。"
            )

    best = max(sessions, key=lambda s: s.revenue_per_1000_viewers)
    if best is latest and len(sessions) >= 3:
        insights.append(
            "This is your best session so far by revenue per 1,000 viewers. "
            "这是目前千次观看成交额最高的一场。"
        )
    elif len(sessions) >= 3:
        insights.append(
            f"Best session so far: {best.date} "
            f"({_fmt_money(best.revenue_per_1000_viewers)} revenue / 1k viewers). "
            f"历史最佳是 {best.date} 那场，可以对照复盘。"
        )

    if not insights:
        insights.append(
            "Numbers are close to the recent average — steady session. "
            "数据和近几场均值接近，发挥稳定。"
        )
    return insights


def render_report(sessions: list[Session]) -> str:
    """Render the full Markdown review report."""
    latest = sessions[-1]
    lines: list[str] = []
    lines.append("# Livestream Review 直播复盘报告")
    lines.append("")
    lines.append(
        f"Sessions recorded 共记录 **{len(sessions)}** 场 · "
        f"latest 最新一场 **{latest.date}**"
    )
    lines.append("")

    lines.append("## Latest session 最新一场")
    lines.append("")
    lines.append("| Metric 指标 | Value 数值 |")
    lines.append("|---|---|")
    for label, getter, formatter in METRIC_ROWS:
        lines.append(f"| {label} | {formatter(getter(latest))} |")
    if latest.avg_watch_seconds is not None:
        lines.append(f"| Avg watch time 平均停留 | {latest.avg_watch_seconds:.0f}s |")
    if latest.duration_minutes is not None:
        lines.append(f"| Duration 时长 | {latest.duration_minutes:.0f} min |")
    if latest.new_followers is not None:
        lines.append(f"| New followers 新增关注 | {_fmt_number(latest.new_followers)} |")
    lines.append("")

    if len(sessions) >= 2:
        previous = sessions[-2]
        baseline = average_session(sessions[:-1][-5:])
        lines.append("## Comparison 对比")
        lines.append("")
        lines.append(
            f"| Metric 指标 | Latest 最新 | Previous 上一场 ({previous.date}) | "
            f"vs Previous | Recent avg 近几场均值 | vs Avg |"
        )
        lines.append("|---|---|---|---|---|---|")
        for label, getter, formatter in METRIC_ROWS:
            cur, prev, avg = getter(latest), getter(previous), getter(baseline)
            lines.append(
                f"| {label} | {formatter(cur)} | {formatter(prev)} | "
                f"{_fmt_delta(cur, prev)} | {formatter(avg)} | {_fmt_delta(cur, avg)} |"
            )
        lines.append("")

    lines.append("## All sessions 全部场次")
    lines.append("")
    lines.append(
        "| Date 日期 | Viewers 观看 | Orders 单数 | Revenue 金额 | "
        "Conversion 转化率 | Revenue/1k 千次成交额 |"
    )
    lines.append("|---|---|---|---|---|---|")
    for s in sessions:
        lines.append(
            f"| {s.date} | {_fmt_number(s.viewers)} | {_fmt_number(s.orders)} | "
            f"{_fmt_money(s.revenue)} | {s.conversion_rate * 100:.2f}% | "
            f"{_fmt_money(s.revenue_per_1000_viewers)} |"
        )
    lines.append("")

    lines.append("## Insights 观察与建议")
    lines.append("")
    for insight in build_insights(sessions):
        lines.append(f"- {insight}")
    lines.append("")
    lines.append("---")
    lines.append("Generated locally by livestream-review-kit. No platform data was scraped.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a Markdown livestream review report from a CSV of session data."
    )
    parser.add_argument("csv", help="Path to the sessions CSV file")
    parser.add_argument(
        "-o", "--out", help="Write the report to this file instead of stdout"
    )
    args = parser.parse_args(argv)

    try:
        sessions = parse_sessions(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    report = render_report(sessions)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"Wrote report for {len(sessions)} session(s) to {args.out}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
