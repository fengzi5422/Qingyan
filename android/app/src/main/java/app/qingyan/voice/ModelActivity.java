package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

/** Only data chosen by the user goes into the installer. Inference stays on VoiceEngine.WORK. */
public final class ModelActivity extends Activity {
    private static final ExecutorService FILES=Executors.newSingleThreadExecutor();
    private LinearLayout body,rows;
    private TextView status,active,open;
    private boolean busy;
    private final Handler ui=new Handler(Looper.getMainLooper());

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll=new ScrollView(this);
        body=column();
        int p=dp(this,20);
        body.setPadding(p,p,p,p);
        scroll.addView(body);
        if (Build.VERSION.SDK_INT>=35) scroll.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(bars.left,bars.top,bars.right,bars.bottom);
            return insets;
        });
        setContentView(scroll);
        add(button(this,"‹  返回轻言",this::finish));
        add(text(this,"模型中心",26,TEXT,true));
        LinearLayout box=column();
        box.setPadding(p,p,p,p);
        box.setBackground(round(this,INK,18));
        box.addView(text(this,"当前模型    ·    本机 CPU",13,MINT,true));
        active=text(this,"",20,WHITE,true);
        box.addView(active);
        add(box);
        status=text(this,"",14,GREEN,true);
        add(status);
        add(text(this,"已安装",17,TEXT,true));
        rows=column(); add(rows);
        open=button(this,"导入 .qymodel 文件",()->{
            if (!busy) startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),42);
        });
        add(open);
        add(text(this,"仅接受轻言签名的 SenseVoice 模型包。导入后点选模型，样本自检通过才会切换。内置模型始终可用。",14,MUTED,false));
        refresh("语音始终在本机识别");
    }

    private LinearLayout column() {
        LinearLayout v=new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        return v;
    }

    private void add(View v) {
        LinearLayout.LayoutParams lp=size(-1,-2);
        lp.topMargin=dp(this,12);
        body.addView(v,lp);
    }

    private void setBusy(String message) {
        busy=true;
        open.setEnabled(false);
        status.setText(message);
    }

    private void item(String id) {
        boolean selected=Models.active().equals(id);
        TextView choice=button(this,Models.label(id)+(selected?"    ✓ 使用中":"    切换"),()->{
            if (!busy && !id.equals(Models.active())) {
                setBusy("正在等待语音任务结束并使用内置样本自检…");
                VoiceEngine.switchTo(id,ok->refresh(ok?"已通过自检并切换":"切换失败，已保留可用模型"));
            }
        });
        choice.setBackground(round(this,selected?0xffd7f4e7:WHITE,14));
        LinearLayout.LayoutParams lp=size(-1,-2);
        lp.bottomMargin=dp(this,7);
        rows.addView(choice,lp);
    }

    private void refresh(String message) {
        if (isDestroyed()) return;
        busy=false;
        open.setEnabled(true);
        status.setText(message);
        active.setText(Models.label(Models.active()));
        rows.removeAllViews();
        item("builtin");
        try {
            for(String name:Models.store().installed()) item(name);
        } catch(IOException e) { status.setText("无法读取已安装模型"); }
    }

    @Override protected void onActivityResult(int code,int result,Intent intent) {
        super.onActivityResult(code,result,intent);
        if (code!=42 || result!=RESULT_OK || intent==null || intent.getData()==null) return;
        Uri uri=intent.getData();
        if (!"content".equals(uri.getScheme())) return;
        setBusy("正在验证签名和文件内容…");
        FILES.execute(()->{
            try (InputStream raw=getContentResolver().openInputStream(uri);
                    InputStream stream=new BufferedInputStream(raw)) {
                String id=Models.store().install(stream);
                ui.post(()->refresh("已导入 "+id+"，点选即可切换"));
            } catch (Exception e) {
                ui.post(()->refresh("导入失败，请检查签名、版本或剩余空间"));
            }
        });
    }
}
