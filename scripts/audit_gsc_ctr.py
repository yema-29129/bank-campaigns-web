#!/usr/bin/env python3
"""Generate a priority report from Google Search Console performance CSV exports."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path


def number(value):
    return Decimal(value.strip().replace(",", "").replace("%", ""))


def choose(row, names):
    for name in names:
        if name in row:
            return row[name]
    raise ValueError(f"Missing CSV column. Expected one of: {', '.join(names)}")


def load_report(path, key_names):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError(f"{path}: missing header")
        records = []
        for line, row in enumerate(reader, 2):
            try:
                label = choose(row, key_names)
                impressions = number(choose(row, ("展示次数", "展现次数", "展示", "曝光", "曝光次数", "曝光數", "曝光次數", "Impressions")))
                rank = number(choose(row, ("排名", "平均排名", "Position")))
                ctr_text = choose(row, ("点击率", "點擊率", "CTR"))
                # GSC renders CTR as a percentage (for example, 0.74%).
                ctr = number(ctr_text)
                if not all(value.is_finite() for value in (impressions, rank, ctr)):
                    raise ValueError("Nonfinite metric")
            except (AttributeError, ValueError, InvalidOperation) as error:
                raise ValueError(f"{path}:{line}: {error}") from error
            if Decimal(0) < rank <= 10 and impressions >= 50 and 0 <= ctr < 1:
                records.append((label, impressions, rank, ctr))
        return sorted(records, key=lambda record: (-record[1], record[2], record[0]))


def section(heading, rows):
    lines = [f"## {heading}", "", "| 项目 | 展示 | 平均排名 | CTR |", "| --- | ---: | ---: | ---: |"]
    for label, impressions, rank, ctr in rows:
        label = label.replace("|", r"\|").replace("\n", " ")
        lines.append(f"| {label} | {impressions} | {rank} | {ctr}% |")
    if not rows:
        lines.extend(["", "没有符合条件的记录。"])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=Path, default=Path("网页.csv"))
    parser.add_argument("--queries", type=Path, default=Path("查询数.csv"))
    parser.add_argument("--output", type=Path, default=Path("gsc-ctr-priority-report.md"))
    args = parser.parse_args()
    try:
        pages = load_report(args.pages, ("热门网页", "热门页面", "热门網頁", "网页", "页面", "網頁", "Top pages"))
        queries = load_report(args.queries, ("热门查询", "熱門查詢", "查询", "查詢", "查询数", "热门查询字词", "Top queries"))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    result = "# GSC 点击率优化清单\n\n平均排名 ≤ 10、展示 ≥ 50、点击率 < 1%。按展示次数降序排列。\n\n"
    result += section("网页", pages) + "\n\n" + section("查询", queries) + "\n"
    args.output.write_text(result, encoding="utf-8")
    print(f"{args.output} · {len(pages)} 个网页、{len(queries)} 条查询")


if __name__ == "__main__":
    main()
