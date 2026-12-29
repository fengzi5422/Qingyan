package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.WindowInsets;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity implements VoiceBar.Host {
    private LinearLayout content;
    private TextView mic, enable, choose;
    private VoiceBar bar;
    private EditText result;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll=new ScrollView(this);
        scroll.setFillViewport(true);
        content=new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        int p=dp(this,20);
        content.setPadding(p,p,p,p);
        scroll.addView(content);
        if (android.os.Build.VERSION.SDK_INT >= 35) {
            scroll.setOnApplyWindowInsetsListener((v,insets) -> {
                android.graphics.Insets cut=insets.getInsets(android.view.WindowInsets.Type.systemBars()
                        | android.view.WindowInsets.Type.displayCutout() | android.view.WindowInsets.Type.ime());
                v.setPadding(cut.left,cut.top,cut.right,cut.bottom);
                return insets;
            });
        }
        setContentView(scroll);
        LinearLayout header=row(this);
        ImageView logo=new ImageView(this);
        logo.setImageResource(R.drawable.mark);
        header.addView(logo,size(dp(this,40),dp(this,40)));
        header.addView(text(this,"  轻言",24,TEXT,true),new LinearLayout.LayoutParams(0,-2,1));
        header.addView(text(this,"●  离线语音输入",13,GREEN,true));
        add(header,0);
        add(text(this,"按住说话，松手输入",24,TEXT,true),24);
        add(text(this,"在下方试说，或用内置样本体验离线识别。",14,MUTED,false),5);
        bar=new VoiceBar(this,this);
        add(bar,14);
        // When the system keyboard is visible, keep only its push-to-talk control.
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            scroll.getViewTreeObserver().addOnGlobalLayoutListener(() -> {
                WindowInsets insets=scroll.getRootWindowInsets();
                if (insets==null) return;
                boolean typing=insets.isVisible(WindowInsets.Type.ime());
                if (typing && bar.getVisibility()==android.view.View.VISIBLE) bar.cancel();
                bar.setVisibility(typing ? android.view.View.GONE : android.view.View.VISIBLE);
            });
        }

        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(this,14),dp(this,8),dp(this,14),dp(this,10));
        box.setBackground(round(this,WHITE,16));
        LinearLayout tools=row(this);
        tools.addView(text(this,"试写区",16,TEXT,true),new LinearLayout.LayoutParams(0,-2,1));
        tools.addView(button(this,"样本自检",bar::demo));
        tools.addView(new android.widget.Space(this),size(dp(this,7),1));
        tools.addView(button(this,"清空",()->{bar.cancel();result.setText("");}));
        box.addView(tools);
        result=new EditText(this);
        result.setHint("启用轻言后，点这里试用语音键盘");
        result.setHintTextColor(0xff718580);
        result.setTextColor(TEXT);
        result.setGravity(Gravity.TOP);
        result.setTextSize(16);
        result.setMinLines(2);
        result.setMaxLines(4);
        result.setBackground(null);
        result.setSaveEnabled(false);
        result.setImportantForAutofill(android.view.View.IMPORTANT_FOR_AUTOFILL_NO);
        box.addView(result);
        box.setFocusableInTouchMode(true);
        box.requestFocus();
        add(box,10);
        add(text(this,"在其他应用中使用",18,TEXT,true),16);
        mic=step("1","允许麦克风",this::permission);
        enable=step("2","启用轻言语音",()->startActivity(new Intent(Settings.ACTION_INPUT_METHOD_SETTINGS)));
        choose=step("3","切换到轻言",()->getSystemService(InputMethodManager.class).showInputMethodPicker());
        add(text(this,"输入框底部会出现语音条。上滑取消录音，点「换键盘」可返回原输入法。",13,MUTED,false),14);
        TextView credit=text(this,"SenseVoiceSmall · 阿里巴巴 FunAudioLLM / FunASR\n由 sherpa-onnx 在本机识别，录音不保存。",12,MUTED,false);
        add(credit,16);
    }

    private void add(android.view.View v,int margin) {
        LinearLayout.LayoutParams lp=size(-1,-2);
        lp.topMargin=dp(this,margin);
        content.addView(v,lp);
    }

    private TextView step(String num,String title,Runnable action) {
        LinearLayout line=row(this);
        line.setBackground(round(this,WHITE,14));
        int edge=dp(this,12);
        line.setPadding(edge,dp(this,4),edge,dp(this,4));
        TextView badge=text(this,num,14,GREEN,true);
        badge.setGravity(Gravity.CENTER);
        badge.setBackground(round(this,0xffd7f4e7,16));
        line.addView(badge,size(dp(this,28),dp(this,28)));
        line.addView(text(this,"   "+title,15,TEXT,true),new LinearLayout.LayoutParams(0,-2,1));
        TextView actionButton=button(this,"",action);
        line.addView(actionButton);
        line.setOnClickListener(v -> action.run());
        add(line,8);
        return actionButton;
    }

    @Override public void permission() {
        if (!permitted() && (shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO)
                || !getPreferences(0).getBoolean("asked",false))) {
            getPreferences(0).edit().putBoolean("asked",true).apply();
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},1);
        } else startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                Uri.parse("package:"+getPackageName())));
    }

    private boolean permitted() {
        return checkSelfPermission(Manifest.permission.RECORD_AUDIO)==PackageManager.PERMISSION_GRANTED;
    }

    @Override protected void onResume() {
        super.onResume();
        refresh();
        bar.bind(false);
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && bar!=null) refresh();
    }

    private void refresh() {
        InputMethodManager imm=getSystemService(InputMethodManager.class);
        boolean enabled=imm.getEnabledInputMethodList().stream()
                .anyMatch(m -> getPackageName().equals(m.getPackageName()));
        String current=Settings.Secure.getString(getContentResolver(),Settings.Secure.DEFAULT_INPUT_METHOD);
        boolean selected=current!=null && current.startsWith(getPackageName()+"/");
        mic.setText(permitted()?"已允许":"去授权");
        enable.setText(enabled?"已启用":"去启用");
        choose.setText(selected?"已选中":"去切换");
    }

    @Override protected void onPause() {
        bar.cancel();
        super.onPause();
    }

    @Override public boolean insert(String text) {
        result.setText(text);
        result.setSelection(text.length());
        return true;
    }
}
