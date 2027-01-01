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
    private TextView mic, enable, choose, access, start, mode;
    private static java.lang.ref.WeakReference<MainActivity> screen=new java.lang.ref.WeakReference<>(null);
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
        header.addView(button(this,"模型中心  ›",()->startActivity(new Intent(this,ModelActivity.class))));
        add(header,0);
        add(text(this,"按住说话，松手输入",24,TEXT,true),24);
        mode=text(this,"",14,GREEN,true);
        add(mode,5);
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
        result.setHint("点击此处试用悬浮球或语音键盘");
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
        if (android.os.Build.VERSION.SDK_INT>=33) {
            add(text(this,"悬浮球  ·  保留原键盘",17,TEXT,true),16);
            access=step("2","无障碍输入服务",this::disclose);
            start=step("3","本次悬浮输入",this::toggle);
            add(text(this,"先点击文字输入框，找到带「更多」的轻言悬浮球。点「说」开始，再点结束输入。也可按住说话，松开输入。上滑或点取消可丢弃，快速拖动换边。「更多」可复制上句或关闭。息屏或闲置 30 分钟自动结束。",13,MUTED,false),10);
            add(button(this,"侧边点不到？把悬浮球移到中间",()->BallService.centerBall(this)),8);
        } else add(text(this,"悬浮输入需要 Android 13 及以上，当前可使用语音键盘。",13,MUTED,false),10);
        add(text(this,"语音键盘  ·  另一种方式",17,TEXT,true),16);
        enable=step("A","启用轻言语音",()->startActivity(new Intent(Settings.ACTION_INPUT_METHOD_SETTINGS)));
        choose=step("B","切换到轻言",()->getSystemService(InputMethodManager.class).showInputMethodPicker());
        add(text(this,"按住说话，松开输入。点下方「拼音」切换全键或九键，选中错字后选词替换。点「语音」返回，点「换键盘」切换输入法。",13,MUTED,false),14);
        TextView credit=text(this,"默认离线 · sherpa-onnx / SenseVoiceSmall\n启用硅基流动后，松开或点停会发送录音。内置样本始终在本机识别。",12,MUTED,false);
        add(credit,16);
    }

    private void disclose() {
        new android.app.AlertDialog.Builder(this).setTitle("允许轻言使用无障碍输入？")
                .setMessage("系统会向轻言提供当前编辑器的输入连接、类型和光标变化。轻言仅用它显示悬浮球并提交你主动听写的文字，不读取页面、保存录音或发送消息。上句最多在内存保留 30 秒，只有点复制才写入剪贴板。\n\n请在无障碍设置中选择「轻言悬浮输入」，随后返回开启本次使用。你可以随时在系统设置关闭此权限，也可以只使用语音键盘。")
                .setNegativeButton("取消",null).setPositiveButton("同意并去设置",(d,i)->
                    startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))).show();
    }

    private void toggle() {
        if (ListeningService.active!=null) ListeningService.active.end();
        else if (!permitted()) permission();
        else if (BallService.connected==null) disclose();
        else if (android.os.Build.VERSION.SDK_INT>=33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED &&
                !getPreferences(0).getBoolean("notificationAsked",false)) {
            getPreferences(0).edit().putBoolean("notificationAsked",true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},2);
        }
        else {
            try {
                startForegroundService(new Intent(this,ListeningService.class));
            } catch (RuntimeException denied) {
                android.widget.Toast.makeText(this,"无法启动，请检查系统权限",android.widget.Toast.LENGTH_LONG).show();
            }
        }
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] grants) {
        super.onRequestPermissionsResult(code,permissions,grants);
        if (code==2 && grants.length>0 && ListeningService.active==null && !isFinishing()) toggle();
    }

    static void updateBall() {
        MainActivity current=screen.get();
        if (current!=null) current.refresh();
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
        mode.setText(Models.mode()+(Cloud.enabled()?"  ·  松开发送录音":"  ·  本地离线"));
        screen=new java.lang.ref.WeakReference<>(this);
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
        if (access!=null) {
            access.setText(BallService.connected!=null?"已启用":"去启用");
            start.setText(ListeningService.active!=null?"关闭":"开启");
        }
        enable.setText(enabled?"已启用":"去启用");
        choose.setText(selected?"已选中":"去切换");
    }

    @Override protected void onPause() {
        screen.clear();
        bar.cancel();
        super.onPause();
    }

    @Override public boolean insert(String text) {
        int a=result.getSelectionStart(), b=result.getSelectionEnd();
        if(a<0 || b<0) a=b=result.length();
        int start=Math.min(a,b);
        result.getText().replace(start,Math.max(a,b),text);
        result.setSelection(start+text.length());
        return true;
    }
}
