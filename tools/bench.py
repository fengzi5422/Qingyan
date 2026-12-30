"""Run one offline ASR against a frozen suite. Never write audio or hypotheses."""

import io
import json
import sys
import tarfile
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
import psutil
import sherpa_onnx
import soundfile as sf
from opencc import OpenCC
from tools.eval_data import files
from tools.score import canonical, distance

from qingyan.core import clean_text
from qingyan.model import MODELS
from qingyan.speech import load_wav

BASE = Path(".cache/bench")
RATE = 16000


def audio(blob):
    data, rate = sf.read(io.BytesIO(blob), dtype="float32", always_2d=True)
    x = data.mean(axis=1)
    if rate != RATE:
        x = np.interp(np.arange(0, len(x), rate / RATE), np.arange(len(x)), x).astype("float32")
    return x


def fleurs(code, total):
    labels = {}
    for line in (BASE / (code + ".tsv")).read_text("utf8").splitlines():
        parts = line.split("\t")
        labels[parts[1]] = parts[3]
    rows = []
    try:
        with tarfile.open(BASE / (code + ".tgz"), "r|gz") as tf:
            for f in tf:
                name = Path(f.name).name
                if not f.isfile() or name not in labels:
                    continue
                x = audio(tf.extractfile(f).read())
                if 1.5 <= len(x) / RATE <= 10:
                    rows.append((x, labels[name]))
                    if len(rows) == total:
                        break
    except (EOFError, tarfile.ReadError):
        pass
    return rows


def sound_controls():
    for label, name in files():
        yield label, audio((BASE / name).read_bytes())


def cases(suite):
    if suite == "regional":
        from tools.regional import regional

        yield from regional()
        return
    mandarin = fleurs("cmn_hans_cn", 25)
    cantonese = fleurs("yue_hant_hk", 25)
    if suite == "speech":
        if len(mandarin) != 25 or len(cantonese) != 25:
            raise ValueError("Incomplete FLEURS data")
        for group, items in (("mandarin", mandarin), ("cantonese", cantonese)):
            for x, ref in items:
                yield group, x, ref
        return
    rng = np.random.default_rng(318)
    controls = list(sound_controls())
    laughs = [x for label, x in controls if label == "laughing"]
    for label, x in controls:
        yield label, x, ""
    for i, (x, ref) in enumerate(mandarin[:20]):
        rms = float(np.sqrt(np.mean(x * x)))
        if not rms:
            continue
        if suite in ("stress", "boost"):
            yield "quiet", np.round(x * (0.00055 / rms) * 32768) / 32768, ref
            yield "noise10", x + rng.normal(0, rms * 0.316, len(x)).astype("float32"), ref
            if laughs:
                laugh = np.resize(laughs[i % len(laughs)], len(x))
                yield (
                    "mixed-laugh",
                    x + laugh * (0.5 * rms / max(1e-5, float(np.sqrt(np.mean(laugh**2))))),
                    ref,
                )


def recognizer(kind):
    if kind == "enhanced":
        from qingyan.packs import Store
        from qingyan.speech import Engine

        return Engine("auto", Store(".cache/test06").verify("qwen3-asr-06b-int8"))
    d = BASE / kind
    cls = sherpa_onnx.OfflineRecognizer
    if kind == "sense":
        return cls.from_sense_voice(
            model=str(MODELS / "model.int8.onnx"),
            tokens=str(MODELS / "tokens.txt"),
            language="auto",
            num_threads=4,
            use_itn=True,
        )
    tok = str(next(d.rglob("vocab.json")).parent)
    if kind == "qwen":
        return cls.from_qwen3_asr(
            conv_frontend=str(d / "conv_frontend.onnx"),
            encoder=str(d / "encoder.int8.onnx"),
            decoder=str(d / "decoder.int8.onnx"),
            tokenizer=tok,
            num_threads=4,
            max_new_tokens=128,
        )
    if kind != "nano":
        raise ValueError(kind)
    return cls.from_funasr_nano(
        encoder_adaptor=str(d / "encoder_adaptor.int8.onnx"),
        llm=str(d / "llm.int8.onnx"),
        embedding=str(d / "embedding.int8.onnx"),
        tokenizer=tok,
        num_threads=4,
        max_new_tokens=128,
    )


def decode(engine, x):
    if hasattr(engine, "decode"):
        return engine.decode(x, RATE)
    stream = engine.create_stream()
    stream.accept_waveform(RATE, np.ascontiguousarray(x, dtype="float32"))
    engine.decode_stream(stream)
    return clean_text(stream.result.text)


def main(kind, suite):
    rows = list(cases(suite))
    if kind == "count":
        from collections import Counter

        print(Counter(row[0] for row in rows))
        return
    cc = OpenCC("t2s")

    def normalize(text):
        return canonical(cc.convert(text))

    start = perf_counter()
    engine = recognizer(kind)
    load = perf_counter() - start
    print(kind, suite, len(rows), "load", round(load, 2), flush=True)
    decode(engine, load_wav(MODELS / "test_wavs/zh.wav")[0])
    results = defaultdict(list)
    for i, (group, x, ref) in enumerate(rows):
        start = perf_counter()
        if suite == "boost":
            from qingyan.speech import prepare, voiced

            text = decode(engine, prepare(x, RATE)) if voiced(x, RATE) else ""
        else:
            text = decode(engine, x)
        elapsed = perf_counter() - start
        ref = normalize(ref)
        hyp = normalize(text)
        results[group].append(
            (len(ref), distance(ref, hyp), len(x) / RATE, elapsed, int(bool(hyp)))
        )
        if i % 10 == 0:
            print(i + 1, round(elapsed, 3), flush=True)
    report = {
        "model": kind,
        "load": round(load, 3),
        "peakMiB": round(psutil.Process().memory_info().peak_wset / 1048576),
    }
    for group, items in results.items():
        chars, err, duration, latency, nonempty = np.asarray(items).T
        report[group] = {
            "n": len(items),
            "chars": int(chars.sum()),
            "errors": int(err.sum()),
            "cer": round(100 * err.sum() / chars.sum(), 2) if chars.sum() else None,
            "seconds": round(duration.sum(), 2),
            "rtf": round(latency.sum() / duration.sum(), 4),
            "median": round(np.median(latency), 3),
            "p95": round(np.percentile(latency, 95), 3),
            "nonempty": int(nonempty.sum()),
        }
    print(json.dumps(report, ensure_ascii=False), flush=True)
    (BASE / f"{kind}-{suite}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
