import pytest

from qingyan.core import Hold, Settings, Target, clean_text, may_write


def test_auto_repeat_never_restarts_hold_or_generates_extra_taps():
    hold = Hold()
    assert hold.press(10, 260)
    assert not hold.press(240, 260)
    assert not hold.tick(269)
    assert hold.tick(270)
    assert not hold.tick(271)
    assert not hold.press(280, 260)
    assert hold.release() == "finish"
    assert hold.release() is None


def test_tap_replays_only_once_and_cancel_consumes_release():
    hold = Hold()
    hold.press(10, 300)
    assert hold.release() == "tap"
    assert hold.release() is None
    hold.press(500, 250)
    hold.cancel()
    assert not hold.tick(800)
    assert hold.release() == "drop"


def test_settings_persist_and_reject_partial_or_broken_config(tmp_path):
    file = tmp_path / "var" / "settings.json"
    assert Settings.load(file).key == "F8"
    prefer = Settings(key="space", delay=380, language="zh", device="麦克风", hud=False)
    prefer.save(file)
    assert Settings.load(file) == prefer
    for bad in ['{"key":"a"}', '{"delay":-4}', "null", "{", '{"hud":"no"}', '{"language":"X"}']:
        file.write_text(bad)
        assert Settings.load(file) == Settings()


@pytest.mark.parametrize("current", [None, Target(22, 10, 4), Target(21, 14, 4), Target(21, 10, 5)])
def test_destination_changed_so_never_type(current):
    assert not may_write(Target(21, 10, 4), current)
    assert may_write(Target(21, 10, 4), Target(21, 10, 4))
    assert not may_write(None, None)


def test_remove_control_tokens_and_prevent_accidental_submit():
    assert clean_text("<|zh|><|NEUTRAL|>  明天   9 点\r\n见。\t") == "明天 9 点 见。"
    assert clean_text(" <|nospeech|> ") == ""
    assert clean_text("OpenAI 和 Python 3.12") == "OpenAI 和 Python 3.12"
