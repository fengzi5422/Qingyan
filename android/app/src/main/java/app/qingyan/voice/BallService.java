package app.qingyan.voice;

import static app.qingyan.voice.Ui.*;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.InputMethod;
import android.app.KeyguardManager;
import android.content.*;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.os.*;
import android.view.*;
import android.view.accessibility.AccessibilityEvent;
import android.view.inputmethod.EditorInfo;
import android.widget.*;

/** Main-thread only. Never requests the accessibility node tree or an event stream. */
public final class BallService extends AccessibilityService implements VoiceEngine.Listener {
    static BallService connected;
    private final BallPolicy policy = new BallPolicy();
    private final Session session = policy.session;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private WindowManager wm;
    private WindowManager.LayoutParams layout;
    private LinearLayout strip;
    private TextView ball;
    private boolean visible, tracking, dragging, discard, menu;
    private float x, y;
    private int dx, dy;
    private long token, started;
    private String recent;
    private final Runnable expire = () -> recent=null;
    private final Runnable dim = () -> strip.setAlpha(.62f);
    private final Runnable reset = () -> idle();
    private final Runnable begin = this::record;

    @Override public InputMethod onCreateInputMethod() {
        return new InputMethod(this) {
            @Override public void onStartInput(EditorInfo info, boolean restarting) {
                super.onStartInput(info,restarting);
                hide();
                policy.editor(info!=null,info==null?0:info.inputType);
                refresh();
            }

            @Override public void onFinishInput() {
                policy.editor(false,0);
                hide();
                super.onFinishInput();
            }

            @Override public void onUpdateSelection(int a,int b,int c,int d,int left,int right) {
                super.onUpdateSelection(a,b,c,d,left,right);
                if ((a!=c || b!=d || left>=0) && (tracking || session.valid(token))) {
                    policy.moved();
                    abort();
                    idle();
                }
            }
        };
    }

    @Override protected void onServiceConnected() {
        super.onServiceConnected();
        connected=this;
        wm=getSystemService(WindowManager.class);
        layout=new WindowManager.LayoutParams(-2,-2,WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
                PixelFormat.TRANSLUCENT);
        layout.gravity=Gravity.TOP | Gravity.LEFT;
        layout.y=getSharedPreferences("ball",0).getInt("y",height()/3);
        layout.x=getSharedPreferences("ball",0).getBoolean("right",true)?width():0;
        strip=row(this);
        strip.setElevation(dp(this,6));
        ball=text(this,"",16,MINT,true);
        ball.setGravity(Gravity.CENTER);
        ball.setContentDescription("轻言，按住说话，上滑取消，轻点菜单，快速拖动移位");
        ball.setOnTouchListener(this::touch);
        strip.addView(ball,size(dp(this,56),dp(this,56)));
        refresh();
        MainActivity.updateBall();
    }

    private Rect bounds() { return wm.getCurrentWindowMetrics().getBounds(); }
    private int width() { return bounds().width(); }
    private int height() { return bounds().height(); }

    private boolean safe() {
        InputMethod input=getInputMethod();
        return connected==this && ListeningService.active!=null && policy.ready()
                && input!=null && input.getCurrentInputStarted()
                && input.getCurrentInputEditorInfo()!=null
                && !Session.sensitive(input.getCurrentInputEditorInfo().inputType)
                && input.getCurrentInputConnection()!=null
                && !getSystemService(KeyguardManager.class).isKeyguardLocked();
    }

    void refresh() {
        if (strip==null || !safe()) { hide(); return; }
        idle();
        if (!visible) {
            try {
                wm.addView(strip,layout);
                visible=true;
            } catch (RuntimeException denied) {
                if (ListeningService.active!=null) ListeningService.active.end();
                Toast.makeText(this,"无法显示悬浮球，请重新开启服务",Toast.LENGTH_SHORT).show();
            }
        }
    }

    private void abort() {
        tracking=discard=dragging=false;
        session.cancel();
        ui.removeCallbacks(begin);
        ui.removeCallbacks(reset);
        ui.removeCallbacks(dim);
    }

    void hide() {
        abort();
        recent=null;
        ui.removeCallbacks(expire);
        if (visible) {
            visible=false;
            try { wm.removeViewImmediate(strip); } catch (IllegalArgumentException ignored) {}
        }
    }

    private void paint(String label,int color) {
        strip.setAlpha(1f);
        ball.setText(label);
        ball.setBackground(round(this,color,30));
    }

    private void idle() {
        if (strip==null) return;
        ui.removeCallbacks(reset);
        ui.removeCallbacks(dim);
        while (strip.getChildCount()>1) strip.removeViewAt(1);
        menu=false;
        paint(Cloud.enabled()?"云":"说",INK);
        ui.postDelayed(dim,3200);
    }

    private void actions() {
        menu=true;
        paint("收起",INK);
        if (recent!=null) strip.addView(button(this,"复制上句",()->{
            if (recent!=null && safe()) {
                getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("轻言",recent));
                recent=null;
            }
            idle();
        }));
        strip.addView(button(this,"关闭",()->{
            if (ListeningService.active!=null) ListeningService.active.end();
        }));
        ui.postDelayed(reset,4200);
    }

    private void record() {
        if (!tracking || dragging || !safe()) { abort(); idle(); return; }
        token=session.start();
        if (token<0) return;
        started=SystemClock.elapsedRealtime();
        ListeningService.active.extend();
        ball.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
        paint(Cloud.enabled()?"云端":"聆听",GREEN);
        VoiceEngine.run(getAssets(),session,token,false,this);
    }

    private boolean touch(View view,MotionEvent e) {
        int action=e.getActionMasked();
        if (action==MotionEvent.ACTION_DOWN) {
            if (session.valid(token)) return true;
            if (menu) { idle(); return true; }
            if (!safe()) { hide(); return true; }
            abort();
            tracking=true;
            x=e.getRawX(); y=e.getRawY(); dx=layout.x; dy=layout.y;
            paint("按住",GREEN);
            ui.postDelayed(begin,180);
        } else if (action==MotionEvent.ACTION_CANCEL || action==MotionEvent.ACTION_POINTER_DOWN) {
            abort(); idle();
        } else if (tracking && (action==MotionEvent.ACTION_MOVE || action==MotionEvent.ACTION_UP)) {
            int mx=Math.round(e.getRawX()-x), my=Math.round(e.getRawY()-y);
            boolean up=action==MotionEvent.ACTION_UP;
            if (session.recording(token)) {
                discard=my < -dp(this,50);
                if (discard) paint("取消",0xffa13b32);
                if (up) {
                    tracking=false;
                    if (session.finish(token,SystemClock.elapsedRealtime()-started,discard)) decoding(token);
                    else feedback("取消");
                }
            } else if (!session.valid(token)) {
                if (dragging || Math.hypot(mx,my)>dp(this,10)) {
                    dragging=true;
                    ui.removeCallbacks(begin);
                    int limit=Math.max(0,width()-dp(this,56));
                    layout.x=Math.max(0,Math.min(limit,dx+mx));
                    layout.y=Math.max(0,Math.min(height()-dp(this,100),dy+my));
                    if (up) {
                        layout.x=layout.x>limit/2?limit:0;
                        getSharedPreferences("ball",0).edit().putInt("y",layout.y)
                                .putBoolean("right",layout.x>0).apply();
                        abort(); idle();
                    }
                    wm.updateViewLayout(strip,layout);
                } else if (up) {
                    abort(); actions();
                }
            }
        }
        return true;
    }

    private void feedback(String message) {
        abort();
        paint(message,INK);
        ui.postDelayed(reset,1400);
    }

    @Override public void level(long id,int millis,int peak) {
        if (session.recording(id) && !discard)
            ball.setText((Cloud.enabled()?"云端":"▂" + (peak>3500?"█":peak>500?"▅":"▂") + "▂")+"\n"+millis/1000+"s");
    }

    @Override public void decoding(long id) {
        if (!session.valid(id)) return;
        if (discard) { feedback("取消"); return; }
        tracking=false;
        paint("识别",INK);
    }

    @Override public void result(long id,String text,String error) {
        if (!session.valid(id)) return;
        if (!policy.deliver(id,safe())) { hide(); return; }
        if (!error.isEmpty() || text.isEmpty()) {
            feedback("重试");
            Toast.makeText(this,error,Toast.LENGTH_SHORT).show();
            return;
        }
        recent=text;
        ui.removeCallbacks(expire);
        ui.postDelayed(expire,30000);
        try {
            getInputMethod().getCurrentInputConnection().commitText(text,1,null);
            feedback("✓");
        } catch (RuntimeException rejected) {
            feedback("轻点");
            Toast.makeText(this,"未能输入，轻点悬浮球可复制上句",Toast.LENGTH_SHORT).show();
        }
    }

    @Override public void onAccessibilityEvent(AccessibilityEvent e) {}
    @Override public void onInterrupt() { abort(); idle(); }

    @Override public void onConfigurationChanged(android.content.res.Configuration config) {
        super.onConfigurationChanged(config);
        if (strip==null) return;
        abort();
        idle();
        layout.x=getSharedPreferences("ball",0).getBoolean("right",true)?width():0;
        layout.y=Math.min(layout.y,Math.max(0,height()-dp(this,100)));
        if (visible) wm.updateViewLayout(strip,layout);
    }

    private void disconnect() {
        hide();
        policy.editor(false,0);
        if (connected==this) {
            connected=null;
            if (ListeningService.active!=null) ListeningService.active.end();
            MainActivity.updateBall();
        }
    }
    @Override public boolean onUnbind(Intent i) { disconnect(); return super.onUnbind(i); }
    @Override public void onDestroy() { disconnect(); super.onDestroy(); }
}
