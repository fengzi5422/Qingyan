from tools.score import canonical, distance


def test_asr_distance():
    assert distance("今天吃饭", "今天吃晚饭") == 1
    assert distance("好的", "") == 2
    assert distance("记事本", "记是") == 2
    assert canonical("Ａ b， 中文！") == "ab中文"
