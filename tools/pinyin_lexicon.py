"""Rebuild the Android-only offline lexicon with jieba 0.42.1 and pypinyin 0.55.0."""

import re
from importlib.metadata import distribution, version
from pathlib import Path

from pypinyin import Style, lazy_pinyin, pinyin

ASSETS = Path(__file__).resolve().parents[1] / "android/app/src/main/assets"
COMMON = [
    "你好",
    "轻言",
    "中国",
    "北京",
    "上海",
    "今天",
    "明天",
    "昨天",
    "后天",
    "早上",
    "晚上",
    "上午",
    "下午",
    "中午",
    "现在",
    "谢谢",
    "好的",
    "知道",
    "可以",
    "好吧",
    "没有",
    "什么",
    "不是",
    "需要",
    "这样",
    "这个",
    "时间",
    "收到",
    "公司",
    "回家",
    "联系",
    "见面",
    "会议",
    "开会",
    "电话",
    "微信",
    "语音",
    "输入",
    "输入法",
    "拼音",
    "键盘",
    "听写",
    "说话",
    "修改",
    "改字",
    "修正",
    "识别",
    "悬浮球",
    "词库",
    "离线",
    "下载",
    "手机",
    "安卓",
    "照片",
    "银行",
    "重庆",
    "音乐",
    "快乐",
    "长大",
    "出差",
    "打车",
    "我",
    "你",
    "他",
    "她",
    "它",
    "的",
    "了",
    "是",
    "在",
    "再",
    "有",
    "和",
    "就",
    "不",
    "一",
    "好",
    "要",
    "到",
    "吗",
    "嗯",
    "啊",
    "呢",
    "吧",
    "行",
    "十",
    "时",
    "事",
    "市",
    "雨",
    "绿",
    "我在",
    "我们",
    "你们",
    "他们",
    "回来",
    "朋友",
    "消息",
    "位置",
    "发给",
    "一下",
    "一会儿",
    "马上",
    "路上",
    "没问题",
    "不好意思",
    "没关系",
    "不客气",
    "麻烦",
    "稍等",
    "再见",
    "吃饭",
    "晚安",
    "早安",
    "上班",
    "下班",
    "小时",
    "分钟",
    "下午好",
    "什么时候",
    "打电话",
    "快递",
    "地址",
    "订单",
    "确认",
    "回复",
    "改成",
    "取消",
    "语音输入",
    "普通话",
    "粤语",
    "方言",
    "九键",
    "全键盘",
]


def main():
    if version("jieba") != "0.42.1" or version("pypinyin") != "0.55.0":
        raise ValueError("请按文件头的版本安装构建依赖")
    entries = {}

    def add(key, word):
        if re.fullmatch("[a-z]{1,24}", key):
            entries[key, word] = None

    def phrase(word):
        parts = lazy_pinyin(word)
        add("".join(parts), word)
        if len(parts) > 1 and re.fullmatch("[a-z]+", "".join(parts)):
            initials[word] = "".join(p[0] for p in parts)

    initials = {}
    for word in COMMON:
        phrase(word)
    source = distribution("jieba").locate_file("jieba/dict.txt")
    rows = []
    for line in source.read_text("utf8").splitlines():
        word, count, _ = line.split()
        if len(word) <= 6 and re.fullmatch("[一-龥]+", word):
            rows.append((int(count), word))
    for _, word in sorted(rows, reverse=True)[:48000]:
        phrase(word)
    for i in range(0x4E00, 0x9FA6):
        char = chr(i)
        try:
            char.encode("gb2312")
        except UnicodeEncodeError:
            continue
        for key in pinyin(char, style=Style.NORMAL, heteronym=True)[0]:
            add(key, char)
    ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / "pinyin.tsv").write_text(
        "".join(f"{k}\t{w}\t{initials.get(w, '') or '-'}\n" for k, w in entries),
        "utf8",
        newline="\n",
    )
    print(len(entries), "pairs", len({w for _, w in entries if len(w) == 1}), "characters")


if __name__ == "__main__":
    main()
