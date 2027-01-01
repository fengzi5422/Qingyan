package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

final class VoiceBar extends LinearLayout implements VoiceEngine.Listener {
    interface Host {
        void permission();
        boolean insert(String text);
    }

    private final Session session = new Session();
    private final Host host;
    private final TextView status, hold;
    private final Wave wave;
    private long token, started;
    private boolean discard, blocked, demo;
    private Runnable afterRecognition;

    void whenSettled(Runnable action) {
        if (session.valid(token) && !session.recording(token)) afterRecognition=action;
        else if (!session.valid(token)) action.run();
    }

    VoiceBar(Context c, Host host) {
        super(c);
        this.host=host;
        setOrientation(VERTICAL);
        int pad=dp(c,16);
        setPadding(pad,dp(c,12),pad,pad);
        setBackground(round(c,INK,20));
        LinearLayout top=row(c);
        status=text(c,"",13,MINT,true);
        status.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
        top.addView(status,new LayoutParams(0,-2,1));
        wave=new Wave(c);
        top.addView(wave,size(dp(c,80),dp(c,32)));
        addView(top);
        hold=text(c,"",18,INK,true);
        hold.setGravity(Gravity.CENTER);
        hold.setClickable(true);
        hold.setOnTouchListener(this::touch);
        LayoutParams lp=size(-1,dp(c,66));
        lp.topMargin=dp(c,8);
        addView(hold,lp);
        reset("");
    }

    private boolean allowed() {
        return getContext().checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED;
    }

    void bind(boolean sensitive) {
        cancel();
        blocked=sensitive;
        reset("");
        if (!blocked) VoiceEngine.warm(getContext().getAssets());
    }

    void cancel() {
        afterRecognition=null;
        session.cancel();
        discard=false;
        reset("");
    }

    private void reset(String message) {
        wave.update(0);
        hold.setBackground(round(getContext(),blocked ? 0xffb6ccc4 : MINT,14));
        status.setText(blocked ? "此输入框已保护" : message.isEmpty() ? (Cloud.enabled()?"●  硅基流动云端":"●  本地识别")+"  ·  单次 20 秒" : message);
        hold.setText(blocked ? "请切换键盘" : allowed() ? (Cloud.enabled()?"按住说话 · 云端":"按住说话") : "点击授权麦克风");
    }

    private boolean touch(View view, MotionEvent event) {
        int action=event.getActionMasked();
        if (blocked) return true;
        if (action==MotionEvent.ACTION_DOWN) {
            if (session.valid(token)) return true;
            if (!allowed()) {
                host.permission();
                return true;
            }
            view.getParent().requestDisallowInterceptTouchEvent(true);
            token=session.start();
            started=SystemClock.elapsedRealtime();
            discard=demo=false;
            status.setText("正在准备…");
            hold.setText("请保持按住");
            view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            VoiceEngine.run(getContext().getAssets(),session,token,false,this);
        } else if (session.recording(token) && !demo) {
            if (action==MotionEvent.ACTION_MOVE || action==MotionEvent.ACTION_UP) {
                discard=event.getY() < -dp(getContext(),12);
                hold.setText(discard ? "松开取消" : "松开输入  ·  上滑取消");
                hold.setBackground(round(getContext(),discard ? 0xffffcfbd : MINT,14));
            }
            if (action==MotionEvent.ACTION_CANCEL || action==MotionEvent.ACTION_POINTER_DOWN) {
                cancel();
            } else if (action==MotionEvent.ACTION_UP) {
                if (session.finish(token,SystemClock.elapsedRealtime()-started,discard)) decoding(token);
                else reset(discard ? "已取消" : "请按住说话");
            }
        }
        return true;
    }

    void demo() {
        if (session.valid(token)) return;
        token=session.start();
        demo=true;
        session.finish(token,500,false);
        decoding(token);
        VoiceEngine.run(getContext().getAssets(),session,token,true,this);
    }

    @Override public void level(long id,int millis,int peak) {
        if (!session.recording(id)) return;
        status.setText((Cloud.enabled()?"●  松开上传    ":"●  正在聆听    ")+millis/1000+" / 20 秒");
        wave.update(Math.min(1f,peak/6000f));
        if (!discard) hold.setText("松开输入  ·  上滑取消");
    }

    @Override public void decoding(long id) {
        if (!session.valid(id)) return;
        if (discard && !demo) { cancel(); return; }
        status.setText(demo ? "正在本机识别内置样本" : Cloud.enabled()?"正在云端识别":"正在本机识别");
        hold.setText("请稍候…");
        wave.update(0);
    }

    @Override public void result(long id,String text,String error) {
        if (!session.consume(id)) return;
        Runnable action=afterRecognition;
        afterRecognition=null;
        if (!error.isEmpty()) reset(error);
        else if (host.insert(text)) reset(demo ? "样本识别完成" : "已输入");
        else reset("输入框已变化，已取消");
        if(action!=null) action.run();
    }

    @Override protected void onDetachedFromWindow() {
        cancel();
        super.onDetachedFromWindow();
    }

    private static final class Wave extends View {
        final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
        final float[] levels=new float[17];
        Wave(Context context) { super(context); paint.setStrokeCap(Paint.Cap.ROUND); }
        void update(float level) {
            System.arraycopy(levels,1,levels,0,levels.length-1);
            levels[levels.length-1]=level;
            if (level==0) java.util.Arrays.fill(levels,0);
            invalidate();
        }
        @Override protected void onDraw(Canvas canvas) {
            float step=getWidth()/17f, mid=getHeight()/2f;
            paint.setColor(MINT);
            paint.setStrokeWidth(step*.54f);
            for(int i=0;i<17;i++) {
                float base=(float)(.1+.55*Math.pow(Math.sin(i*.81),2)*Math.sin(i*Math.PI/16));
                float len=Math.max(base,levels[i])*(mid-3),x=step*(i+.5f);
                paint.setAlpha((int)(110+140*Math.max(base,levels[i])));
                canvas.drawLine(x,mid-len,x,mid+len,paint);
            }
        }
    }
}
