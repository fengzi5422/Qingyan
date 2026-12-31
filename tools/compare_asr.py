"""Paired, bounded comparisons on public data. Network use requires explicit --cloud."""

import argparse
import csv
import getpass
import hashlib
import json
import os
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
from tools.score import canonical, distance

from qingyan import cloud
from qingyan.model import MODELS
from qingyan.packs import Store
from qingyan.speech import Engine, load_wav, voiced

LOCAL = ("sense", "qwen")
REMOTE = ("sf-sense", "sf-tele")
RATE = 16000
LIMIT = 72
REPORT = Path(".cache/bench/paired.json")
ONCE = Path(".cache/sf-compare.bin")
ENHANCED = "qwen3-asr-06b-int8"


def consume(path):
    option = cloud.read(path)
    if not option:
        raise ValueError("请在本机输入密钥")
    path.unlink()
    return option.key


def online(model, key, x):
    option = cloud.Option(cloud.MODELS[REMOTE.index(model)], key, fallback=False)
    return cloud.transcribe(option, x, RATE, lambda: True)


def save(path, report):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(report, indent=2), encoding="utf8")
    temp.replace(path)


def run(rows, models, submit, path, normalize):
    if not 0 < len(rows) <= LIMIT or not models or set(models) - set(LOCAL + REMOTE):
        raise ValueError("评测规模或模型不符合约定")
    fingerprint = hashlib.sha256()
    for group, x, ref in rows:
        if x.ndim != 1 or not 0 < len(x) <= RATE * 10 or not np.isfinite(x).all():
            raise ValueError("样本格式或长度错误")
        fingerprint.update(json.dumps([group, ref, len(x)]).encode())
        fingerprint.update(np.asarray(x, dtype="<f4").tobytes())
    stamp = fingerprint.hexdigest()
    if path.exists():
        report = json.loads(path.read_text(encoding="utf8"))
        if report["fingerprint"] != stamp:
            raise ValueError("样本集改变，拒绝混用结果")
    else:
        report = {"fingerprint": stamp, "scores": {}}
    for index, (group, x, ref) in enumerate(rows):
        reference = normalize(ref)
        for model in models if index % 2 == 0 else models[::-1]:
            scores = report["scores"].setdefault(model, {})
            row_id = str(index)
            if row_id in scores:
                continue
            # A timeout may still incur a charge. Never rebill a reserved item on restart.
            item = {
                "group": group,
                "seconds": len(x) / RATE,
                "chars": len(reference),
                "status": "pending",
            }
            scores[row_id] = item
            if model in REMOTE:
                save(path, report)
            start = perf_counter()
            try:
                text = submit(model, x)
            except cloud.Unavailable:
                item["status"] = "failed"
                save(path, report)
                raise
            elapsed = perf_counter() - start
            actual = normalize(text)
            item.update(
                status="ok",
                latency=round(elapsed, 5),
                nonempty=int(bool(actual)),
                errors=distance(reference, actual),
                voiced=bool(voiced(x, RATE)),
            )
            if model in REMOTE or index % 5 == 0:
                save(path, report)
        if (index + 1) % 8 == 0:
            print("已完成", index + 1, "/", len(rows), flush=True)
    save(path, report)
    return report


def summary(report, model, groups):
    records = [row for row in report["scores"][model].values() if row["group"] in groups]
    valid = [row for row in records if row["status"] == "ok"]
    seconds = sum(i["seconds"] for i in valid)
    chars = sum(i["chars"] for i in valid)
    errors = sum(i["errors"] for i in valid if i["chars"])
    delays = [i["latency"] for i in valid]
    return {
        "n": len(valid),
        "failed": len(records) - len(valid),
        "seconds": round(seconds, 2),
        "chars": chars,
        "errors": errors,
        "exact": sum(i["chars"] > 0 and i["errors"] == 0 for i in valid),
        "nonempty": sum(i["nonempty"] for i in valid),
        "cer": round(100 * errors / chars, 2) if chars else None,
        "median": round(float(np.median(delays)), 3) if valid else None,
        "p95": round(float(np.percentile(delays, 95)), 3) if valid else None,
        "rtf": round(sum(delays) / seconds, 4) if seconds else None,
        "gated": sum(not i["voiced"] for i in valid),
    }


def merge(first, second):
    if first["fingerprint"] != second["fingerprint"] or set(first["scores"]).intersection(
        second["scores"]
    ):
        raise ValueError("样本不同或模型重复")
    return {"fingerprint": first["fingerprint"], "scores": first["scores"] | second["scores"]}


def paired(data):
    """Compare exactly the same successful requests. Report failures separately."""
    scores = data["scores"]
    ids = set.intersection(
        *({i for i, v in records.items() if v["status"] == "ok"} for records in scores.values())
    )
    return {
        "fingerprint": data["fingerprint"],
        "scores": {
            model: {i: row for i, row in rows.items() if i in ids} for model, rows in scores.items()
        },
    }


def breakdown(data):
    common = paired(data)
    groups = list(
        dict.fromkeys(row["group"] for scores in data["scores"].values() for row in scores.values())
    )
    dialects = [g for g in groups if g.startswith("dialect-")]
    selections = [("speech", [g for g in groups if g != "laughing"]), ("dialects", dialects)]
    for group, names in selections + [(g, [g]) for g in groups]:
        for model in common["scores"]:
            stats = summary(common, model, names)
            outcomes = [
                row["status"] for row in data["scores"][model].values() if row["group"] in names
            ]
            stats.update(
                received=outcomes.count("ok"),
                failed=outcomes.count("failed"),
                pending=outcomes.count("pending"),
            )
            yield model, group, stats


def show(data, export=None):
    for model, scores in data["scores"].items():
        print(
            model,
            "全部状态",
            {
                s: sum(r["status"] == s for r in scores.values())
                for s in ("ok", "failed", "pending")
            },
        )
    rows = []
    for model, group, stats in breakdown(data):
        print(model, group, json.dumps(stats), flush=True)
        rows.append({"model": model, "group": group, **stats})
    if export and rows:
        with export.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def load_local(model):
    start = perf_counter()
    folder = None
    if model == "qwen":
        store = Store(".cache/test06")
        if ENHANCED not in store.installed():
            with Path("dist", ENHANCED + ".qymodel").open("rb") as src:
                store.install(src)
            start = perf_counter()
        folder = store.verify(ENHANCED)
    engine = Engine("auto", folder)
    print("含验签加载秒", round(perf_counter() - start, 3), flush=True)
    if not engine.decode(*load_wav(MODELS / "test_wavs/zh.wav")):
        raise ValueError("本机样本自检失败")
    return engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--local", choices=LOCAL)
    mode.add_argument("--cloud", action="store_true", help="会发送公开样本，并可能产生费用")
    mode.add_argument("--summary", action="store_true")
    mode.add_argument("--count", action="store_true")
    parser.add_argument(
        "--report", type=Path, default=REPORT, help="只含逐条计数和耗时的 JSON 路径"
    )
    parser.add_argument("--also", type=Path, help="汇总时合并另一次同样本、不同模型的记录")
    parser.add_argument("--csv", type=Path, help="将共享成功样本的统计导出至指定 CSV")
    args = parser.parse_args()
    if args.summary:
        data = json.loads(args.report.read_text(encoding="utf8"))
        if args.also:
            data = merge(data, json.loads(args.also.read_text(encoding="utf8")))
        show(data, args.csv)
        return
    if args.also or args.csv:
        parser.error("--also 和 --csv 仅供 --summary 使用")
    from opencc import OpenCC
    from tools.paired_samples import samples

    rows = list(samples())
    print(
        "每个模型样本数",
        len(rows),
        "音频秒",
        round(sum(len(x) / RATE for _, x, _ in rows), 2),
        flush=True,
    )
    if args.count:
        return
    cc = OpenCC("t2s")

    def normalize(text):
        return canonical(cc.convert(text))

    if args.local:
        engine = load_local(args.local)

        def submit(model, x):
            return engine.decode(x, RATE)

        models = (args.local,)
    else:
        key = consume(ONCE) if ONCE.is_file() else os.environ.get("SILICONFLOW_API_KEY", "").strip()
        if not key and sys.stdin.isatty():
            key = getpass.getpass(
                "仅本次进程使用。发送本批公开测试音频至两个硅基流动模型，可能收费。输入 API Key 或回车取消 > "
            ).strip()
        if not key:
            raise SystemExit("需要在本机提供硅基流动密钥")
        cloud.Option(cloud.MODELS[0], key)

        def submit(model, x):
            return online(model, key, x)

        models = REMOTE
    try:
        data = run(rows, models, submit, args.report, normalize)
    except cloud.Unavailable:
        raise SystemExit("硅基流动请求失败。已暂停，不自动重试，不使用本地结果替代。") from None
    for model in models:
        print(model, "完成", len(data["scores"][model]), flush=True)


if __name__ == "__main__":
    main()
