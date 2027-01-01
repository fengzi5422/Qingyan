package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;

import android.content.Intent;
import android.inputmethodservice.InputMethodService;
import android.view.View;
import android.view.KeyEvent;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class VoiceIme extends InputMethodService implements VoiceBar.Host, TypingBoard.Host {
    private VoiceBar bar;
    private final Composition pending=new Composition();
    private InputConnection editor;
    private boolean protectedField,selected;
    private TypingBoard board;
    private LinearLayout actions;
    private TextView typing;

    @Override public boolean onEvaluateFullscreenMode() { return false; }

    @Override public View onCreateInputView() {
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(PAPER);
        int pad=dp(this,8);
        root.setPadding(pad,pad,pad,pad);
        if(android.os.Build.VERSION.SDK_INT>=35) {
            // The IME's back and keyboard-switch targets can extend above the gesture pill.
            int reserve=dp(this,48);
            root.setPadding(pad,pad,pad,pad+reserve);
            root.setOnApplyWindowInsetsListener((v,insets)->{
                int bottom=insets.getInsets(android.view.WindowInsets.Type.navigationBars()).bottom;
                v.setPadding(pad,pad,pad,pad+Math.max(reserve,bottom));
                return insets;
            });
        }
        bar=new VoiceBar(this,this);
        root.addView(bar);
        board=new TypingBoard(this,this,pending);
        board.setVisibility(View.GONE);
        root.addView(board);
        actions=row(this);
        typing=key(actions,"拼音",1.5f,()->{
            if (!ready()) return;
            bar.setVisibility(View.GONE);
            actions.setVisibility(View.GONE);
            board.setVisibility(View.VISIBLE);
            board.open();
        });
        typing.setBackground(round(this,MINT,10));
        key(actions,"换键盘",1.7f,() ->
            getSystemService(InputMethodManager.class).showInputMethodPicker());
        key(actions,"，",1,() -> insert("，"));
        key(actions,"。",1,() -> insert("。"));
        key(actions,"空格",1.4f,() -> insert(" "));
        key(actions,"删除",1.4f,this::erase);
        key(actions,"收起",1.4f,() -> requestHideSelf(0));
        root.addView(actions);
        return root;
    }

    private TextView key(LinearLayout row,String title,float weight,Runnable task) {
        TextView key=button(this,title,()->bar.whenSettled(task));
        key.setSingleLine();
        key.setTextSize(title.length()>2?12:14);
        key.setPadding(0,0,0,0);
        key.setBackground(round(this,WHITE,10));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(this,46),weight);
        lp.setMargins(dp(this,2),dp(this,7),dp(this,2),0);
        row.addView(key,lp);
        return key;
    }

    @Override public void onStartInput(EditorInfo info,boolean restarting) {
        super.onStartInput(info,restarting);
        detach();
        pending.bind(info==null?null:info.packageName,info==null || Session.sensitive(info.inputType));
    }

    @Override public void onStartInputView(EditorInfo info,boolean restarting) {
        super.onStartInputView(info,restarting);
        editor=getCurrentInputConnection();
        protectedField=info==null || Session.sensitive(info.inputType);
        selected=info!=null && info.initialSelStart>=0 && info.initialSelEnd>=0
                && info.initialSelStart!=info.initialSelEnd;
        typing.setEnabled(!protectedField);
        typing.setAlpha(protectedField?0.35f:1f);
        if(!protectedField && restarting && board.getVisibility()==View.VISIBLE) board.open();
        else voice();
        bar.bind(protectedField);
    }

    @Override public void onUpdateSelection(int oldStart,int oldEnd,int start,int end,int left,int right) {
        super.onUpdateSelection(oldStart,oldEnd,start,end,left,right);
        selected=start>=0 && end>=0 && start!=end;
        if (bar!=null && (oldStart!=start || oldEnd!=end)) bar.cancel();
    }

    private void detach() {
        editor=null;
        if(board!=null) board.pause();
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
        if (board!=null) voice();
        if (bar!=null) bar.cancel();
        super.onWindowHidden();
    }

    private boolean ready() {
        return !protectedField && isInputViewShown() && editor!=null && editor==getCurrentInputConnection();
    }

    @Override public boolean insert(String text) {
        if(!ready()) return false;
        try {
            // The editor replaces its current selection atomically. Never read or rewrite the full field.
            return editor.commitText(text,1);
        } catch(RuntimeException lostEditor) { return false; }
    }

    @Override public void erase() {
        if(!ready()) return;
        if(selected) editor.commitText("",1);
        else editor.deleteSurroundingTextInCodePoints(1,0);
    }

    @Override public void cursor(boolean right) {
        if(ready()) sendDownUpKeyEvents(right?KeyEvent.KEYCODE_DPAD_RIGHT:KeyEvent.KEYCODE_DPAD_LEFT);
    }

    @Override public void voice() {
        board.pause();
        board.setVisibility(View.GONE);
        bar.setVisibility(View.VISIBLE);
        actions.setVisibility(View.VISIBLE);
    }

    @Override public void hide() {
        voice();
        requestHideSelf(0);
    }

    @Override public void permission() {
        startActivity(new Intent(this,MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP));
    }
}
