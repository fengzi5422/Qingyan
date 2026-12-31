"""Offline release check. Score public samples in memory and only print aggregates."""

from collections import Counter, defaultdict

import numpy as np
from opencc import OpenCC
from tools.bench import cases
from tools.paired_samples import pcm, samples
from tools.score import canonical, distance

from qingyan.frontend import levels, pure_laughter
from qingyan.speech import Engine, prepare, voiced


def main():
    cc = OpenCC("t2s")

    def norm(t):
        return canonical(cc.convert(t))

    def score(group, x, r):
        t = engine.decode(x, 16000)
        stats[group].update(
            n=1, chars=len(norm(r)), edits=distance(norm(r), norm(t)), written=int(bool(t))
        )

    stats = defaultdict(Counter)
    engine = Engine("auto")
    for group, x, r in cases("stress"):
        if group not in ("quiet", "noise10"):
            continue
        if group == "quiet":
            x = pcm(x * 0.40)
            if voiced(x, 16000):
                score("very-soft", x, r)
            else:
                stats["very-soft"]["missed"] += 1
            continue
        x = pcm(x)
        # Isolate the effect of the spectral mask at the same gain and sampling rate.
        rms = float(np.sqrt(np.mean(levels(x, 16000)[:-1])))
        raw = x * min(48, max(1, 0.012 / rms))
        t = engine._infer(engine.recognizer, raw, 16000)
        stats["noise-raw"].update(
            n=1, chars=len(norm(r)), edits=distance(norm(r), norm(t)), written=int(bool(t))
        )
        score("noise-filtered", x, r)

    rows = list(samples())
    for group, x, r in rows:
        key = "speech" if r else "laugh"
        stats[key].update(n=1, filtered=int(pure_laughter(prepare(x, 16000))))
    for lang in ("zh", "yue"):
        engine = Engine(lang)
        for group, x, r in rows:
            if group.startswith("dialect-") and (lang == "yue") == group.endswith("cantonese"):
                score(lang, x, r)
    for label, values in stats.items():
        print(label, dict(values), flush=True)


if __name__ == "__main__":
    main()
