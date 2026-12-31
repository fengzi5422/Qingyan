"""Build the same bounded, public sample set for every local and remote backend."""

import json
import re
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

WESR = Path(".cache/bench/wesr")
SETS = {"laughing": (465, 290, 291, 380, 234, 366, 178), "whispering": (252, 353, 446)}


def reference(text, tag):
    parts = re.findall(f"<{tag}>(.*?)</{tag}>", text)
    if (
        not any(c.isalnum() for c in re.sub(r"\[[^\]]*\]", "", "".join(parts)))
        or set(re.findall(r"</?([a-z_]+)>", text)) != {tag}
        or "music" in text.lower()
    ):
        raise ValueError("非预期的事件标记")
    return re.sub(r"<[^>]+>|\[[^\]]+\]", "", text)


def fetch_wesr():
    WESR.mkdir(parents=True, exist_ok=True)
    index = {i: tag for tag, ids in SETS.items() for i in ids}
    for offset in (150, 250, 350, 450):
        ids = {n for n in index if offset <= n < offset + 100}
        if all((WESR / f"{n}.wav").exists() and (WESR / f"{n}.json").exists() for n in ids):
            continue
        url = f"https://datasets-server.huggingface.co/rows?dataset=yfish%2FWESR-Bench&config=default&split=zh&offset={offset}&length=100"
        with urllib.request.urlopen(url, timeout=50) as reply:
            batch = json.load(reply)
        for item in batch["rows"]:
            n = item["row_idx"]
            if n not in ids:
                continue
            row = item["row"]
            reference(row["sentence"], index[n])
            url = row["audio"][0]["src"]
            if (
                urlsplit(url).hostname != "datasets-server.huggingface.co"
                or urlsplit(url).scheme != "https"
            ):
                raise ValueError("未知数据来源")
            try:
                with urllib.request.urlopen(url, timeout=45) as response:
                    data = response.read(2500000)
            except OSError:
                raise RuntimeError("语音获取失败") from None
            (WESR / f"{n}.wav").write_bytes(data)
            (WESR / f"{n}.json").write_text(
                json.dumps({"row_idx": n, "row": {"sentence": row["sentence"]}}), encoding="utf8"
            )


def samples():
    from tools.bench import audio, cases

    counts = Counter()
    for suite in ("speech", "regional", "stress"):
        for group, x, ref in cases(suite):
            if suite == "regional":
                if group == "Mandarin":
                    continue
                limit = 2 if group.startswith("Wu-") else 3
            elif group in ("mandarin", "cantonese", "quiet", "mixed-laugh"):
                limit = 7
            elif group == "laughing":
                limit = 4
            else:
                continue
            if counts[group] >= limit:
                continue
            counts[group] += 1
            if suite == "regional" or group == "cantonese":
                group = "dialect-" + ("Wu" if group.startswith("Wu-") else group)
            yield group, pcm(x), ref
    if sum(counts.values()) != 62:
        raise ValueError("分组样本数量不完整")
    for tag, indices in SETS.items():
        for n in indices:
            row = json.loads((WESR / f"{n}.json").read_text(encoding="utf8"))
            if row["row_idx"] != n:
                raise ValueError("样本编号错误")
            x = audio((WESR / f"{n}.wav").read_bytes())
            yield "natural-" + tag, pcm(x), reference(row["row"]["sentence"], tag)


def pcm(x):
    return np.rint(np.clip(x, -1, 32767 / 32768) * 32768).astype(np.float32) / 32768


if __name__ == "__main__":
    fetch_wesr()
