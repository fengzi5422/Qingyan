"""Turn saved counts into a weighted, auditable markdown summary."""

import json
from pathlib import Path


def report():
    base = Path(".cache/bench")
    data = {}
    for suite in ("speech", "regional", "stress"):
        data[suite] = [
            json.loads((base / f"{kind}-{suite}.json").read_text(encoding="utf8"))
            for kind in ("sense", "nano", "qwen")
        ]
    out = [
        "| 语料 | 条数 | 参考字数 | SenseVoice | Fun-ASR-Nano | Qwen3-ASR |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for suite, runs in data.items():
        for name in list(runs[0])[3:]:
            row = runs[0][name]
            fields = [name, str(row["n"]), str(row["chars"])]
            for group in runs:
                score = group[name]
                assert score["n"] == row["n"] and score["chars"] == row["chars"]
                fields.append(
                    f"{score['cer']:.2f}% · {score['median']:.3f}s"
                    if score["chars"]
                    else f"非空 {score['nonempty']}"
                )
            out.append("| " + " | ".join(fields) + " |")
    for i, kind in enumerate(("sense", "nano", "qwen")):
        combined = []
        for suite in ("speech", "regional"):
            results = list(data[suite][i].values())[3:]
            combined.extend(results)
            for name, rows in [(suite, results)] + (
                [("combined", combined)] if suite == "regional" else []
            ):
                errors = sum(r["errors"] for r in rows)
                chars = sum(r["chars"] for r in rows)
                sec = sum(r["seconds"] for r in rows)
                rtf = sum(r["seconds"] * r["rtf"] for r in rows) / sec
                print(
                    kind,
                    name,
                    errors,
                    chars,
                    round(100 * errors / chars, 2),
                    round(sec, 2),
                    round(rtf, 4),
                )
    return "\n".join(out)


if __name__ == "__main__":
    print(report())
