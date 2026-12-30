"""Fetch public test corpora only, under the ignored .cache/bench directory."""

import csv
import subprocess
from collections import Counter
from pathlib import Path

BASE = Path(".cache/bench")
HF = "https://huggingface.co/datasets/"
ESC = "https://raw.githubusercontent.com/karolpiczak/ESC-50/master/"
CONTROLS = ("laughing", "coughing", "breathing", "crying_baby", "keyboard_typing")


def get(name, url, *args):
    path = BASE / name
    if path.exists():
        return
    tmp = path.with_suffix(path.suffix + ".part")
    subprocess.run(
        ["curl.exe", "-fsSL", "--retry", "3", *args, "--output", str(tmp), url], check=True
    )
    tmp.replace(path)


def files():
    counts = Counter()
    with (BASE / "esc.csv").open(encoding="utf8") as file:
        for row in csv.DictReader(file):
            label = row["category"]
            if row["fold"] != "1" or label not in CONTROLS or counts[label] >= 4:
                continue
            name = row["filename"]
            if not name.endswith(".wav") or Path(name).name != name:
                raise ValueError(name)
            counts[label] += 1
            yield label, name
    if sum(counts.values()) != 20:
        raise ValueError("Incomplete controls")


def main():
    BASE.mkdir(exist_ok=True, parents=True)
    for code in ("cmn_hans_cn", "yue_hant_hk"):
        prefix = HF + "google/fleurs/resolve/main/data/" + code + "/"
        get(code + ".tsv", prefix + "test.tsv")
        get(code + ".tgz", prefix + "audio/test.tar.gz", "--range", "0-41943039")
    get("ke.parquet", HF + "TwinkStart/KeSpeech/resolve/main/data/test-00000-of-00008.parquet")
    get("wu.parquet", HF + "ASLP-lab/WenetSpeech-Wu-Bench/resolve/main/understanding/asr.parquet")
    get("esc.csv", ESC + "meta/esc50.csv")
    for _, name in files():
        get(name, ESC + "audio/" + name)


if __name__ == "__main__":
    main()
