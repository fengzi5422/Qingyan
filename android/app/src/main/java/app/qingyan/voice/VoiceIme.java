package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;

import android.content.Intent;
import android.inputmethodservice.InputMethodService;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class VoiceIme extends InputMethodService implements VoiceBar.Host {
    private VoiceBar bar;
    private InputConnection editor;
    private boolean protectedField;

    @Override public boolean onEvaluateFullscreenMode() { return false; }

    @Override public View onCreateInputView() {
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(PAPER);
        int pad=dp(this,8);
        root.setPadding(pad,pad,pad,pad);
        bar=new VoiceBar(this,this);
        root.addView(bar);
        LinearLayout actions=row(this);
        key(actions,"换键盘",1.7f,() ->
            getSystemService(InputMethodManager.class).showInputMethodPicker());
        key(actions,"，",1,() -> insert("，"));
        key(actions,"。",1,() -> insert("。"));
        key(actions,"空格",1.4f,() -> insert(" "));
        key(actions,"删除",1.4f,() -> {
            if (ready()) editor.deleteSurroundingTextInCodePoints(1,0);
        });
        key(actions,"收起",1.4f,() -> requestHideSelf(0));
        root.addView(actions);
        return root;
    }

    private void key(LinearLayout row,String title,float weight,Runnable task) {
        TextView key=button(this,title,()->{bar.cancel();task.run();});
        key.setPadding(0,0,0,0);
        key.setBackground(round(this,WHITE,10));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(this,46),weight);
        lp.setMargins(dp(this,2),dp(this,7),dp(this,2),0);
        row.addView(key,lp);
    }

    @Override public void onStartInput(EditorInfo info,boolean restarting) {
        super.onStartInput(info,restarting);
        detach();
    }

    @Override public void onStartInputView(EditorInfo info,boolean restarting) {
        super.onStartInputView(info,restarting);
        editor=getCurrentInputConnection();
        protectedField=info==null || Session.sensitive(info.inputType);
        bar.bind(protectedField);
    }

    @Override public void onUpdateSelection(int oldStart,int oldEnd,int start,int end,int left,int right) {
        super.onUpdateSelection(oldStart,oldEnd,start,end,left,right);
        if (bar!=null && (oldStart!=start || oldEnd!=end)) bar.cancel();
    }

    private void detach() {
        editor=null;
        if (bar!=null) bar.cancel();
    }

    @Override public void onFinishInputView(boolean finishing) {
        detach();
        super.onFinishInputView(finishing);
    }

    @Override public void onFinishInput() {
        detach();
        super.onFinishInput();
    }

    @Override public void onWindowHidden() {
        if (bar!=null) bar.cancel();
        super.onWindowHidden();
    }

    private boolean ready() {
        return !protectedField && isInputViewShown() && editor!=null && editor==getCurrentInputConnection();
    }

    @Override public boolean insert(String text) {
        return ready() && editor.commitText(text,1);
    }

    @Override public void permission() {
        startActivity(new Intent(this,MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP));
    }
}
