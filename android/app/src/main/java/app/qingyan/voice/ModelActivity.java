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
    private volatile boolean cancelled;
    private TextView check,release,download,stop,language,remote;
    private Updates feed;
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
        box.addView(text(this,"当前识别方式",13,MINT,true));
        active=text(this,"",20,WHITE,true);
        box.addView(active);
        add(box);
        status=text(this,"",14,GREEN,true);
        add(status);
        add(text(this,"离线模式",17,TEXT,true));
        rows=column(); add(rows);
        language=button(this,"",this::languageSettings);
        add(language);
        add(text(this,"极速适合日常短句。高精度适合方言和带笑说话，语言自动判断。",14,MUTED,false));
        remote=button(this,"",this::cloudSettings);
        add(remote);
        add(text(this,"硅基流动需自备 API Key，启用后上传录音，可能收费。",14,MUTED,false));
        add(text(this,"录音在本机自动增益、抑制稳定底噪、过滤纯笑声。",14,MUTED,false));
        open=button(this,"导入 .qymodel 文件",()->{
            if (!busy) startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),42);
        });
        add(open);
        add(text(this,"仅接受轻言签名包。增强包占用更多内存，建议预留 2.2 GB 存储空间。通过样本自检后切换。",14,MUTED,false));
        add(text(this,"应用和模型更新",17,TEXT,true));
        add(text(this,"仅点击检查或下载时访问 GitHub，不上传录音或文字。",14,MUTED,false));
        check=button(this,"检查更新  ·  v"+PackStore.VERSION,this::checkNow);
        release=button(this,"下载新版应用",()->{
            if (feed==null || busy) return;
            try { startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(Updates.BASE+"/tag/v"+feed.app))); }
            catch (android.content.ActivityNotFoundException e) { status.setText("请使用浏览器访问 GitHub Releases"); }
        });
        download=button(this,"下载模型",this::downloadNow);
        stop=button(this,"取消下载",()->cancelled=true);
        for(TextView v:new TextView[]{check,release,download,stop}) add(v);
        release.setVisibility(View.GONE);
        download.setVisibility(View.GONE);
        stop.setVisibility(View.GONE);
        refresh(Cloud.enabled()?"松开发送录音。切回本地将删除密钥。":"本机离线识别，不上传录音");
    }

    private void languageSettings() {
        if(busy || Cloud.enabled() || !"builtin".equals(Models.active())) return;
        new android.app.AlertDialog.Builder(this)
            .setTitle("极速模式 · 识别语言")
            .setSingleChoiceItems(Models.NAMES,Models.language(),(dialog,index)->{
                dialog.dismiss();
                if(index==Models.language()) return;
                setBusy("正在本机试用所选语言…");
                VoiceEngine.switchTo("builtin",index,ok->refresh(ok?"已应用语言设置":"语言切换失败，保留原设置"));
            }).setNegativeButton("取消",null).show();
    }

    private void cloudSettings() {
        if (busy) return;
        LinearLayout panel=column();
        int p=dp(this,20);
        panel.setPadding(p,0,p,0);
        panel.addView(text(this,"启用后，松开会将录音发送给硅基流动，包含试说、键盘和悬浮球。服务可能收费。密钥使用 Android Keystore 加密保存。切回本地可删除密钥。",14,TEXT,false));
        Spinner model=new Spinner(this);
        model.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,CloudAudio.MODELS));
        model.setSelection(Cloud.index());
        panel.addView(model);
        EditText key=new EditText(this);
        key.setSaveEnabled(false);
        key.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        key.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        key.setHint(Cloud.enabled()?"留空沿用原 API Key":"填写自己的 API Key");
        key.setSingleLine(true);
        panel.addView(key);
        CheckBox wifi=new CheckBox(this), fallback=new CheckBox(this);
        wifi.setText("仅在 Wi-Fi 下发送");
        wifi.setChecked(Cloud.wifiOnly());
        fallback.setText("网络或服务不可用时在本机重试");
        fallback.setChecked(Cloud.fallback());
        panel.addView(wifi); panel.addView(fallback);
        ScrollView scroll=new ScrollView(this);
        scroll.addView(panel);
        android.app.AlertDialog.Builder dialog=new android.app.AlertDialog.Builder(this)
                .setTitle("云端轻量 · 硅基流动").setView(scroll)
                .setNegativeButton("取消",null)
                .setPositiveButton("同意并启用",(d,which)->{
                    String secret=key.getText().toString().trim();
                    int choice=model.getSelectedItemPosition();
                    boolean local=fallback.isChecked(),wifiOnly=wifi.isChecked();
                    setBusy("正在加密保存…");
                    FILES.execute(()->{
                        try {
                            Cloud.enable(secret,choice,local,wifiOnly);
                            VoiceEngine.warm(getAssets());
                            ui.post(()->refresh("云端已启用，松开将发送录音"));
                        } catch(Exception e) { ui.post(()->refresh("无法启用，请检查密钥或系统凭据服务")); }
                    });
                });
        if (Cloud.enabled()) dialog.setNeutralButton("停用并清除密钥",(d,which)->local(Models.active()));
        android.app.AlertDialog window=dialog.create();
        window.setOnDismissListener(d->key.setText(""));
        window.show();
    }

    private void local(String id) {
        if (busy) return;
        try { if (Cloud.enabled()) Cloud.disable(); }
        catch(IOException e) { refresh("无法保存设置，请重试"); return; }
        if (Models.active().equals(id)) {
            VoiceEngine.warm(getAssets());
            refresh("已切回本机并删除密钥");
            return;
        }
        setBusy("正在等待语音任务结束并用内置样本自检…");
        VoiceEngine.switchTo(id,Models.language(),ok->refresh(ok?"已切换至本机离线模型":"切换失败，请检查模型和可用内存。增强模型需约 2.1 GiB 空闲内存。"));
    }

    private void checkNow() {
        if (busy) return;
        setBusy("正在向 GitHub 请求签名清单…");
        FILES.execute(()->{
            try {
                Updates latest=Updates.check(Models.store());
                ui.post(()->{
                    feed=latest;
                    release.setVisibility(feed.upgrade?View.VISIBLE:View.GONE);
                    release.setText("打开 v"+feed.app+" 下载页");
                    download.setText("下载 "+feed.id+"  ·  "+Math.round(feed.bytes/1048576.0)+" MiB");
                    String message=feed.upgrade?"有新版应用。":"应用已是最新。";
                    if(!feed.compatible) message+="请先升级应用。";
                    else if(java.util.Arrays.asList(feed.store.installed()).contains(feed.id)) message+="推荐模型已安装。";
                    else if(feed.id.equals("sensevoice-20240717")) message+="参考包与内置模型相同，无需重复下载。";
                    else message+="有可下载的离线模型。";
                    refresh(message);
                    if(download.getVisibility()==View.VISIBLE)
                        download.post(()->((ScrollView)body.getParent()).smoothScrollTo(0,download.getTop()));
                });
            } catch (Exception e) { ui.post(()->refresh("检查失败，请检查网络或稍后重试。")); }
        });
    }

    private void downloadNow() {
        if (busy || feed==null) return;
        setBusy("正在连接 GitHub…");
        stop.setVisibility(View.VISIBLE);
        cancelled=false;
        FILES.execute(()->{
            try {
                String name=feed.download(n->ui.post(()->status.setText(n==100?"正在校验…":"下载中  "+n+"%")),()->cancelled);
                ui.post(()->refresh("已安装 "+name+"，点选即可切换"));
            } catch(Exception e) {
                ui.post(()->refresh(cancelled?"下载已暂停，再次下载可续传":"下载失败，请检查网络、空间或文件校验。"));
            }
        });
    }

    @Override protected void onDestroy() {
        cancelled=true;
        super.onDestroy();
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
        check.setEnabled(false);
        ((ScrollView)body.getParent()).smoothScrollTo(0,0);
        open.setEnabled(false);
        status.setText(message);
    }

    private void item(String id) {
        boolean selected=!Cloud.enabled() && Models.active().equals(id);
        TextView choice=button(this,Models.label(id)+(selected?"    ✓ 使用中":Cloud.enabled()?"   切回并清密钥":"    切换"),()->{
            if (!busy && !selected) local(id);
        });
        choice.setBackground(round(this,selected?0xffd7f4e7:WHITE,14));
        LinearLayout.LayoutParams lp=size(-1,-2);
        lp.bottomMargin=dp(this,7);
        rows.addView(choice,lp);
    }

    private void refresh(String message) {
        if (isDestroyed()) return;
        busy=false;
        check.setEnabled(true);
        stop.setVisibility(View.GONE);
        download.setVisibility(feed!=null && feed.compatible &&
                !java.util.Arrays.asList(feed.store.installed()).contains(feed.id)?View.VISIBLE:View.GONE);
        open.setEnabled(true);
        status.setText(message);
        active.setText(Models.mode());
        language.setVisibility(!Cloud.enabled() && Models.active().equals("builtin")?View.VISIBLE:View.GONE);
        language.setText("极速语言  ·  "+Models.NAMES[Models.language()]+"   ›");
        remote.setText(Cloud.enabled()?"云端轻量  ·  管理密钥与服务  ›":"云端轻量  ·  TeleSpeechASR   ›");
        rows.removeAllViews();
        item("builtin");
        try {
            String[] ids=Models.store().installed();
            if(!java.util.Arrays.asList(ids).contains(Models.QWEN)) {
                TextView get=button(this,"高精度 · Qwen3-ASR    检查下载  ›",this::checkNow);
                get.setBackground(round(this,WHITE,14));
                rows.addView(get,size(-1,-2));
            }
            for(String name:ids) item(name);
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
