package app.qingyan.voice;

import java.io.FileInputStream;
import java.util.List;
import java.util.stream.Collectors;

public final class TypingTest {
    static List<String> words(Pinyin dict,String key) {
        return dict.find(key).stream().map(v->v.word).collect(Collectors.toList());
    }

    public static void main(String[] args) throws Exception {
        try (FileInputStream in=new FileInputStream("android/app/src/main/assets/pinyin.tsv")) {
            Pinyin dict=new Pinyin(in);
            assert !words(dict,"nihao").isEmpty() && words(dict,"nihao").get(0).equals("你好");
            assert words(dict,"64426").contains("你好");
            assert words(dict,"94664486").contains("中国");
            assert words(dict,"mingtian").contains("明天");
            assert words(dict,"yinhang").contains("银行");
            assert words(dict,"shuru").contains("输入");
            assert words(dict,"shur").contains("输入");
            assert words(dict,"jintain").contains("今天");
            assert words(dict,"zongguo").contains("中国");
            assert words(dict,"yu").contains("雨");
            assert words(dict,"lv").contains("绿");
            assert words(dict,"qy").contains("轻言");
            assert words(dict,"shi").size()>12;
            assert words(dict,"").isEmpty();
            assert words(dict,"!@").isEmpty();
            assert words(dict,"abcdefghijklmnopqrstuvwxyzzzzz").isEmpty();
            Composition c=new Composition();
            c.append('n'); c.append('i'); c.append('h');
            assert c.backspace() && c.code().equals("ni");
            c.clear(); assert !c.backspace();
            for(char ch:"nihaomingtian".toCharArray()) c.append(ch);
            Pinyin.Pick first=dict.find(c.code()).stream().filter(k->k.word.equals("你好")).findFirst().orElseThrow();
            assert first.used==5;
            c.accept(first);
            assert c.code().equals("mingtian");
            c.accept(dict.find(c.code()).get(0));
            assert c.code().isEmpty();
            for(int i=0;i<50;i++) c.append('a');
            assert c.code().length()<=24;
            assert words(dict,"ni426").contains("你好");
            assert words(dict,"64hao").contains("你好");
            c.clear();
            c.bind("editor",false);
            for(char ch:"ni42".toCharArray()) c.append(ch);
            long old=c.ticket();
            c.pause(100);
            c.bind("editor",false);
            c.resume(120);
            assert c.code().equals("ni42") && !c.current(old);
            c.append('6');
            assert words(dict,c.code()).contains("你好");
            c.pause(150);
            c.pause(120000);
            c.resume(120151);
            assert c.code().isEmpty();
            c.append('9'); c.pause(130000);
            c.bind("another",false);
            assert c.code().isEmpty();
            c.append('9');
            c.bind("another",true);
            assert c.code().isEmpty();
            c.append('9');
            assert !c.current(c.ticket()-1);
            long generation=c.ticket();
            assert c.current(generation);
            c.clear(); c.append('9');
            assert !c.current(generation);
            assert !Pinyin.nearby("zhe","zhao");
            assert Pinyin.nearby("gongzuo","gonzuo");
            assert Pinyin.nearby("tomg","tong");
            assert !Pinyin.nearby("hao","hao");
            assert words(dict,"nh").contains("你好");
            assert words(dict,"chongqing").contains("重庆");
            assert words(dict,"ni").get(0).equals("你");
            assert words(dict,"64").contains("你");
            assert words(dict,"de").get(0).equals("的");
            System.out.println("PASS: QWERTY, T9, completions, typo suggestions, partial choices, switching, expiry and isolated drafts");
        }
    }
}
