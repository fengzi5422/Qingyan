package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;

import android.content.Context;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.IOException;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** A local composition stays on the keyboard until the user chooses a candidate. */
final class TypingBoard extends LinearLayout {
    interface Host {
        boolean insert(String text);
        void erase();
        void cursor(boolean right);
        void voice();
        void hide();
    }

    private enum Mode { PINYIN, NINE, ENGLISH, SYMBOLS }
    private static final ExecutorService LOOKUP=Executors.newSingleThreadExecutor();
    // Only the lookup worker accesses the dictionary.
    private static Pinyin dictionary;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final Composition pending;
    private final Host host;
    private final LinearLayout candidates,keys;
    private final HorizontalScrollView scroll;
    private final TextView status;
    private Mode mode;
    private boolean caps;
    private Pinyin.Pick first;
    private long selectWhenReady=-1;

    TypingBoard(Context context,Host host,Composition pending) {
        super(context);
        this.host=host;
        this.pending=pending;
        setOrientation(VERTICAL);
        status=text(context,"",13,GREEN,true);
        status.setSingleLine();
        status.setPadding(dp(context,8),0,0,0);
        addView(status,size(-1,dp(context,24)));
        scroll=new HorizontalScrollView(context);
        scroll.setHorizontalScrollBarEnabled(false);
        candidates=row(context);
        scroll.addView(candidates);
        addView(scroll,size(-1,dp(context,46)));
        keys=new LinearLayout(context);
        keys.setOrientation(VERTICAL);
        addView(keys);
    }

    void open() { switchTo(preferred()); }

    private Mode preferred() {
        return getContext().getSharedPreferences("typing",0).getBoolean("nine",false)
                ?Mode.NINE:Mode.PINYIN;
    }

    private boolean composing() {
        return mode==Mode.PINYIN || mode==Mode.NINE;
    }

    void pause() {
        pending.pause(SystemClock.elapsedRealtime());
        selectWhenReady=-1;
        first=null;
        status.setText("");
        candidates.removeAllViews();
        main.removeCallbacks(expire);
        if(!pending.code().isEmpty()) main.postDelayed(expire,120000);
    }

    private final Runnable expire=this::expireDraft;

    private void expireDraft() { pending.expire(SystemClock.elapsedRealtime()); }

    private void reset() {
        pending.clear();
        selectWhenReady=-1;
        first=null;
        status.setText("");
        candidates.removeAllViews();
    }

    private LinearLayout line() {
        LinearLayout r=row(getContext());
        keys.addView(r,size(-1,-2));
        return r;
    }

    private void key(LinearLayout r,String label,float weight,int color,Runnable action) {
        Context c=getContext();
        TextView v=button(c,label,action);
        v.setPadding(0,0,0,0);
        v.setTextSize(label.length()==1?18:13);
        v.setTextColor(color==INK?MINT:TEXT);
        v.setBackground(round(c,color,9));
        LayoutParams lp=new LayoutParams(0,dp(c,44),weight);
        lp.setMargins(dp(c,2),dp(c,3),dp(c,2),0);
        r.addView(v,lp);
    }

    private void switchTo(Mode next) {
        pause();
        mode=next;
        if(composing()) {
            main.removeCallbacks(expire);
            pending.resume(SystemClock.elapsedRealtime());
            getContext().getSharedPreferences("typing",0).edit().putBoolean("nine",mode==Mode.NINE).apply();
        }
        keys.removeAllViews();
        caps=false;
        build();
        refresh();
    }

    private void build() {
        if(mode==Mode.NINE) {
            String[] labels={"1 ，。","2 ABC","3 DEF","4 GHI","5 JKL","6 MNO","7 PQRS","8 TUV","9 WXYZ"};
            for(int i=0;i<3;i++) {
                LinearLayout r=line();
                for(int j=0;j<3;j++) {
                    int pos=3*i+j;
                    key(r,labels[pos],1,WHITE,()->{
                        if(pos==0) switchTo(Mode.SYMBOLS);
                        else type((char)('1'+pos));
                    });
                }
                if(i==0) key(r,"删除",0.84f,0xffdae7e4,this::backspace);
                else if(i==1) key(r,"，",0.84f,WHITE,()->punctuation("，"));
                else key(r,"。",0.84f,WHITE,()->punctuation("。"));
            }
        } else if(mode==Mode.SYMBOLS) {
            characters(line(),"1234567890");
            characters(line(),"，。？！、：；“”");
            LinearLayout r=line();
            characters(r,".,@-_/（）");
            key(r,"删除",1.8f,0xffdae7e4,this::backspace);
        } else {
            characters(line(),"qwertyuiop");
            LinearLayout middle=line();
            int inset=dp(getContext(),14);
            middle.setPadding(inset,0,inset,0);
            characters(middle,"asdfghjkl");
            LinearLayout r=line();
            if(mode==Mode.ENGLISH) key(r,caps?"小写":"大写",1.5f,MINT,()->{
                caps=!caps;
                keys.removeAllViews();
                build();
            });
            else key(r,"，",1.5f,WHITE,()->punctuation("，"));
            characters(r,"zxcvbnm");
            key(r,"删除",1.6f,0xffdae7e4,this::backspace);
        }
        LinearLayout r=line();
        key(r,"语音",1.45f,INK,host::voice);
        if(mode==Mode.SYMBOLS || mode==Mode.ENGLISH)
            key(r,"拼音",1.35f,MINT,()->switchTo(preferred()));
        else key(r,mode==Mode.NINE?"26 键":"九键",1.35f,MINT,
                ()->switchTo(mode==Mode.NINE?Mode.PINYIN:Mode.NINE));
        key(r,mode==Mode.SYMBOLS?"ABC":"123",1.2f,WHITE,
                ()->switchTo(mode==Mode.SYMBOLS?Mode.ENGLISH:Mode.SYMBOLS));
        key(r,"空格",2.5f,WHITE,this::space);
        if(mode==Mode.NINE || mode==Mode.PINYIN) key(r,"英",1,WHITE,()->switchTo(Mode.ENGLISH));
        key(r,mode==Mode.ENGLISH?".":"。",1,WHITE,()->punctuation(mode==Mode.ENGLISH?".":"。"));
        key(r,"收起",1.25f,0xffdae7e4,host::hide);
    }

    private void characters(LinearLayout r,String letters) {
        for(char letter:letters.toCharArray()) {
            char value=caps?Character.toUpperCase(letter):letter;
            key(r,String.valueOf(value),1,WHITE,()->{
                if(mode==Mode.PINYIN) type(value);
                else host.insert(String.valueOf(value));
            });
        }
    }

    private void punctuation(String value) {
        if(!composing() || pending.code().isEmpty()) host.insert(value);
        else if(first!=null && first.used==pending.code().length()) {
            if(host.insert(first.word+value)) { reset(); refresh(); }
        } else status.setText("请先选择候选词");
    }

    private void type(char key) { pending.append(key); refresh(); }

    private void backspace() {
        if(composing() && pending.backspace()) refresh();
        else host.erase();
    }

    private void space() {
        if(!composing() || pending.code().isEmpty()) host.insert(" ");
        else if(first!=null) pick(first,pending.ticket());
        else selectWhenReady=pending.ticket();
    }

    private void pick(Pinyin.Pick item,long ticket) {
        if(!pending.current(ticket) || !isShown()) return;
        if(host.insert(item.word)) {
            pending.accept(item);
            refresh();
        } else reset();
    }

    private void chip(String label,boolean primary,Runnable task) {
        TextView v=button(getContext(),label,task);
        v.setTextColor(primary?MINT:GREEN);
        v.setTextSize(primary?18:16);
        v.setTypeface(Typeface.DEFAULT,primary?Typeface.BOLD:Typeface.NORMAL);
        v.setBackground(round(getContext(),primary?INK:WHITE,12));
        int pad=dp(getContext(),12);
        v.setPadding(pad,0,pad,0);
        LayoutParams lp=size(-2,dp(getContext(),42));
        lp.rightMargin=dp(getContext(),5);
        candidates.addView(v,lp);
    }

    private void refresh() {
        String code=composing()?pending.code():"";
        candidates.removeAllViews();
        scroll.scrollTo(0,0);
        first=null;
        selectWhenReady=-1;
        if(code.isEmpty()) {
            status.setText(mode==Mode.ENGLISH?"英文":mode==Mode.SYMBOLS?"数字与符号":
                    (mode==Mode.NINE?"九键":"全拼")+"  ·  选中错字后输入拼音替换");
            chip("←",false,()->host.cursor(false));
            chip("→",false,()->host.cursor(true));
            for(String s:new String[]{"，","。","？","！","、","："})
                chip(s,false,()->host.insert(s));
            return;
        }
        status.setText(code+"    ·    正在查词");
        long ticket=pending.ticket();
        LOOKUP.execute(()->{
            if(!pending.current(ticket)) return;
            try {
                if(dictionary==null) dictionary=new Pinyin(getContext().getAssets().open("pinyin.tsv"));
                if(!pending.current(ticket)) return;
                List<Pinyin.Pick> matches=dictionary.find(code);
                main.post(()->{
                    if(!pending.current(ticket) || !isShown()) return;
                    first=matches.isEmpty()?null:matches.get(0);
                    if(first!=null && selectWhenReady==ticket) { pick(first,ticket); return; }
                    status.setText(code+(first==null?"    ·    请检查拼音":"    ·    "+first.reading+"    向左滑动选词"));
                    for(Pinyin.Pick item:matches) chip(item.word,item==first,()->pick(item,ticket));
                    chip("清空",false,()->{ reset(); refresh(); });
                });
            } catch(IOException e) {
                main.post(()->{ if(pending.current(ticket)) status.setText("词库不可用，请切换英文或语音"); });
            }
        });
    }

    @Override protected void onDetachedFromWindow() {
        pause();
        super.onDetachedFromWindow();
    }
}
