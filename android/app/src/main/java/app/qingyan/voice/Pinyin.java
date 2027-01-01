package app.qingyan.voice;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Frequency-ordered offline dictionary. No editor context, learned history or network. */
final class Pinyin {
    private static final String DIGITS="22233344455566677778889999";
    private static final int LIMIT=96;

    static final class Pick {
        final String word, reading;
        final int used;
        Pick(Entry e,int used) {
            word=e.word;
            reading=e.key;
            this.used=used;
        }
    }

    private static final class Entry {
        final String key,word,shortKey,digits;
        Entry(String line) throws IOException {
            int a=line.indexOf(9), b=line.lastIndexOf(9);
            if (a<1 || b<=a+1) throw new IOException("词库格式错误");
            key=line.substring(0,a);
            word=line.substring(a+1,b);
            shortKey=line.substring(b+1);
            StringBuilder code=new StringBuilder();
            for(int i=0;i<key.length();i++) code.append(DIGITS.charAt(key.charAt(i)-'a'));
            digits=code.toString();
        }
    }

    private final List<Entry> entries=new ArrayList<>();
    Pinyin(InputStream in) throws IOException {
        try(BufferedReader reader=new BufferedReader(new InputStreamReader(in,StandardCharsets.UTF_8))) {
            for(String line;(line=reader.readLine())!=null;) entries.add(new Entry(line));
        }
    }

    // One insertion, deletion, substitution or adjacent transposition.
    static boolean nearby(String a,String b) {
        if(Math.abs(a.length()-b.length())>1) return false;
        int i=0, common=Math.min(a.length(),b.length());
        while(i<common && a.charAt(i)==b.charAt(i)) i++;
        if(i==common) return a.length()!=b.length();
        if(a.length()!=b.length()) {
            return a.length()>b.length()?a.regionMatches(i+1,b,i,common-i):
                    b.regionMatches(i+1,a,i,common-i);
        }
        if(a.regionMatches(i+1,b,i+1,common-i-1)) return true;
        return i+1<common && a.charAt(i)==b.charAt(i+1) && a.charAt(i+1)==b.charAt(i)
                && a.regionMatches(i+2,b,i+2,common-i-2);
    }

    // After switching layouts a digit still stands for its own group of letters.
    private static boolean mixedPrefix(String input,Entry e) {
        for(int i=0;i<Math.min(input.length(),e.key.length());i++) {
            char c=input.charAt(i);
            if(c!=e.key.charAt(i) && c!=e.digits.charAt(i)) return false;
        }
        return true;
    }

    List<Pick> find(String input) {
        if(input.isEmpty() || input.length()>24 || !input.matches("[a-z2-9]+"))
            return Collections.emptyList();
        boolean nine=input.matches("[2-9]+");
        boolean mixed=!nine && !input.matches("[a-z]+");
        int n=input.length(), longest=0;
        List<Entry> exact=new ArrayList<>(), initials=new ArrayList<>(), prefix=new ArrayList<>(),
                spelling=new ArrayList<>(), partial=new ArrayList<>();
        for(Entry e:entries) {
            String key=nine?e.digits:e.key;
            if(mixed && !mixedPrefix(input,e)) continue;
            if(mixed?key.length()==n:key.equals(input)) exact.add(e);
            else if(!nine && e.shortKey.equals(input)) initials.add(e);
            else if(prefix.size()<24 && (mixed?key.length()>n:key.startsWith(input))) prefix.add(e);
            else if(key.length()>=longest && (mixed?key.length()<n:input.startsWith(key))) {
                if(key.length()>longest) {
                    longest=key.length();
                    partial.clear();
                }
                if(partial.size()<24) partial.add(e);
            } else if(!mixed && n>=4 && spelling.size()<12 && nearby(input,key)) spelling.add(e);
        }
        LinkedHashMap<String,Pick> out=new LinkedHashMap<>();
        add(out,exact,n,LIMIT);
        add(out,initials,n,12);
        add(out,prefix,n,6);
        add(out,spelling,n,12);
        add(out,partial,longest,24);
        add(out,prefix,n,24);
        return new ArrayList<>(out.values());
    }

    private static void add(Map<String,Pick> out,List<Entry> from,int used,int limit) {
        for(int i=0;i<Math.min(from.size(),limit) && out.size()<LIMIT;i++) {
            Entry e=from.get(i);
            if(!out.containsKey(e.word)) out.put(e.word,new Pick(e,used));
        }
    }
}
