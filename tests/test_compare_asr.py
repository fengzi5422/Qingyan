import json
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest
from tools import compare_asr as bench


def samples():
    x = np.ones(8000, dtype=np.float32) * 0.1
    return [("mandarin", x, "原句不能出现在日志"), ("laughing", x, "")]


def test_continuous_laughter_must_contain_spoken_words():
    from tools.paired_samples import reference

    assert reference("[laughs]<laughing>你说得对</laughing>了", "laughing") == "你说得对了"
    for text in (
        "[laughs]你好",
        "<laughing></laughing>好的",
        "<singing>唱歌</singing><laughing>有话</laughing>",
    ):
        with pytest.raises(ValueError):
            reference(text, "laughing")


def test_matched_score_weighting_and_private_results(tmp_path):
    path = tmp_path / "report.json"
    rows = samples()

    def answer(model, x):
        return "原句不能出现在日志"

    bench.run(rows, ["sense"], answer, path, lambda text: text)
    data = json.loads(path.read_text("utf8"))
    assert "原句" not in path.read_text("utf8")
    assert bench.summary(data, "sense", ["mandarin"])["cer"] == 0
    ctrl = bench.summary(data, "sense", ["laughing"])
    assert ctrl["nonempty"] == 1 and ctrl["cer"] is None
    assert ctrl["n"] == 1 and ctrl["seconds"] == 0.5
    with pytest.raises(ValueError):
        bench.run([("mandarin", rows[0][1], "改了")], ["sense"], answer, path, str)
    with pytest.raises(ValueError):
        bench.run([("mandarin", rows[0][1] * 2, rows[0][2]), rows[1]], ["sense"], answer, path, str)


def test_online_order_no_repost_or_fallback_on_failure(tmp_path):
    path = tmp_path / "scores.json"
    called = []

    def submit(model, x):
        called.append(model)
        if len(called) == 2:
            raise bench.cloud.Unavailable("secret-fake-key")
        return "示例"

    with pytest.raises(bench.cloud.Unavailable):
        bench.run(samples(), bench.REMOTE, submit, path, str)
    assert called == list(bench.REMOTE)
    assert "secret-fake-key" not in path.read_text("utf8")
    bench.run(samples(), bench.REMOTE, submit, path, str)
    assert called == list(bench.REMOTE) + list(reversed(bench.REMOTE))
    assert Counter(called) == Counter({name: 2 for name in bench.REMOTE})
    data = json.loads(path.read_text("utf8"))
    assert bench.summary(data, bench.REMOTE[1], ["mandarin"])["failed"] == 1
    assert bench.summary(data, bench.REMOTE[1], ["mandarin"])["cer"] is None


def test_no_cloud_without_opt_in_or_beyond_budget(tmp_path):
    with pytest.raises(ValueError):
        bench.run(samples() * 37, bench.REMOTE, lambda *_: pytest.fail("sent"), tmp_path / "x", str)
    with pytest.raises(ValueError):
        bench.run(
            [("x", np.zeros(160001), "文字")],
            bench.REMOTE,
            lambda *_: pytest.fail("sent"),
            tmp_path / "x",
            str,
        )
    with pytest.raises(ValueError):
        bench.run(samples(), ["unknown"], lambda *_: pytest.fail("sent"), tmp_path / "x", str)
    with pytest.raises(ValueError):
        bench.online("wrong", "fake-key", samples()[0][1])


def test_one_time_key_consumed_and_fallback_off(tmp_path, monkeypatch):
    path = tmp_path / "one-time.bin"
    path.write_bytes(b"sealed")
    monkeypatch.setattr(bench.cloud, "read", lambda p: SimpleNamespace(key="fake-only"))
    key = bench.consume(path)
    assert key == "fake-only" and not path.exists()

    def post(option, x, rate, valid):
        assert option.key == key and not option.fallback
        assert rate == 16000 and valid()
        return "测试"

    monkeypatch.setattr(bench.cloud, "transcribe", post)
    assert bench.online(bench.REMOTE[0], key, samples()[0][1]) == "测试"


def test_common_subset_and_paired_report_exclude_partial_requests(tmp_path):
    left = bench.run(samples(), bench.LOCAL, lambda *_: "测试", tmp_path / "local.json", str)
    right = bench.run(samples(), bench.REMOTE, lambda *_: "测试", tmp_path / "remote.json", str)
    right["scores"][bench.REMOTE[0]]["0"] = {"group": "mandarin", "status": "failed"}
    full = bench.merge(left, right)
    assert set(full["scores"]) == set(bench.LOCAL + bench.REMOTE)
    assert bench.summary(bench.paired(full), "sense", ["mandarin"])["n"] == 0
    assert bench.summary(bench.paired(full), "sense", ["laughing"])["n"] == 1
    assert bench.summary(full, bench.REMOTE[0], ["mandarin"])["failed"] == 1
    combined = {(m, g): row for m, g, row in bench.breakdown(full)}
    assert combined[bench.REMOTE[0], "speech"]["failed"] == 1
    assert combined["sense", "speech"]["received"] == 1
    assert combined["sense", "speech"]["n"] == 0
    with pytest.raises(ValueError):
        bench.merge(left, left)
    right["fingerprint"] = "mismatch"
    with pytest.raises(ValueError):
        bench.merge(left, right)


def test_weighted_cer_and_separate_controls(tmp_path):
    rows = samples()
    rows[0] = ("dialect-Wu", rows[0][1], "甲乙丙")
    rows.append(("dialect-Beijing", rows[0][1], "甲"))
    data = bench.run(rows, ["sense"], lambda *_: "甲", tmp_path / "x", str)
    items = {(model, group): values for model, group, values in bench.breakdown(data)}
    assert items["sense", "dialects"]["cer"] == 50
    assert items["sense", "speech"]["n"] == 2
    assert items["sense", "speech"]["exact"] == 1
    assert items["sense", "laughing"]["cer"] is None
    assert items["sense", "laughing"]["nonempty"] == 1
    assert items["sense", "speech"]["errors"] == 2
    assert items["sense", "speech"]["p95"] >= items["sense", "speech"]["median"]
