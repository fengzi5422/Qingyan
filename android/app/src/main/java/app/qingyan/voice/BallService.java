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
    private TextView ball,side;
    private final BallGesture gesture=new BallGesture();
    private boolean visible, tracking, discard, menu;
    private float x, y;
    private int dx, dy;
    private long token, started;
    private String recent;
    private final Runnable expire = () -> {
        recent=null;
        if(menu) idle();
    };
    private final Runnable dim = () -> strip.setAlpha(.62f);
    private final Runnable reset = () -> idle();
    private final Runnable begin = () -> {
        if (tracking && gesture.hold()==BallGesture.Action.START_HOLD) record();
    };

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
                if (BallPolicy.cursorChanged(a,b,c,d) && (tracking || session.valid(token))) {
                    policy.moved();
                    abort();
                    idle();
                    Toast.makeText(BallService.this,"光标已移动，已取消",Toast.LENGTH_SHORT).show();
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
        layout.width=dp(this,112);
        restorePosition();
        strip=row(this);
        strip.setElevation(dp(this,6));
        ball=text(this,"",16,MINT,true);
        ball.setGravity(Gravity.CENTER);
        ball.setClickable(true);
        ball.setOnClickListener(v->accessibleClick());
        ball.setOnTouchListener(this::touch);
        strip.addView(ball,size(dp(this,60),dp(this,60)));
        side=button(this,"更多",this::sideAction);
        side.setPadding(0,0,0,0);
        strip.addView(side,size(dp(this,52),dp(this,48)));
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
        tracking=discard=false;
        gesture.cancel();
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

    private void position(int left,int top) {
        int edge=dp(this,22);
        android.graphics.Insets gestures=wm.getCurrentWindowMetrics().getWindowInsets()
                .getInsets(WindowInsets.Type.systemGestures());
        edge=Math.max(edge,Math.max(gestures.left,gestures.right)+dp(this,4));
        layout.x=BallPolicy.position(left,width(),layout.width,edge);
        layout.y=BallPolicy.position(top,height(),dp(this,60),dp(this,40));
    }

    private void restorePosition() {
        SharedPreferences prefs=getSharedPreferences("ball",0);
        int side=prefs.getBoolean("right",true)?width():0;
        position(prefs.getBoolean("center",false)?(width()-layout.width)/2:side,
                prefs.getInt("y",height()/3));
    }

    static void centerBall(Context context) {
        context.getSharedPreferences("ball",0).edit().putBoolean("center",true).remove("y").apply();
        BallService service=connected;
        if(service!=null && service.strip!=null) {
            service.abort();
            service.idle();
            service.restorePosition();
            if(service.visible) service.wm.updateViewLayout(service.strip,service.layout);
        }
        Toast.makeText(context,"已移到屏幕中间偏上，点输入框后可试用",Toast.LENGTH_SHORT).show();
    }

    private void idle() {
        if (strip==null) return;
        ui.removeCallbacks(reset);
        ui.removeCallbacks(dim);
        menu=false;
        ball.setContentDescription("轻言，点一下开始再点一下输入，或按住说话，上滑取消");
        side.setText("更多");
        paint(Cloud.enabled()?"云":"说",INK);
        ui.postDelayed(dim,3200);
    }

    private void sideAction() {
        if (tracking || session.valid(token)) {
            feedback("取消");
            return;
        }
        if (menu) {
            if (recent!=null) {
                if (!safe()) { unavailable(); return; }
                getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("轻言",recent));
                recent=null;
                feedback("已复制");
            } else if (ListeningService.active!=null) ListeningService.active.end();
            return;
        }
        ui.removeCallbacks(reset);
        ui.removeCallbacks(dim);
        menu=true;
        paint("返回",INK);
        ball.setContentDescription("返回悬浮输入");
        side.setText(recent!=null?"复制":"关闭");
        ui.postDelayed(reset,4200);
    }

    private void record() {
        if (!safe()) { unavailable(); return; }
        token=session.start();
        if (token<0) { feedback("重试"); return; }
        started=SystemClock.elapsedRealtime();
        ListeningService.active.extend();
        ball.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
        side.setText("取消");
        ball.setContentDescription(gesture.tapping()?"正在录音，轻点完成":"录音中，松开输入");
        paint("准备",GREEN);
        VoiceEngine.run(getAssets(),session,token,false,this);
    }

    private void unavailable() {
        hide();
        Toast.makeText(this,"输入连接已改变，请重新点选普通输入框",Toast.LENGTH_SHORT).show();
    }

    private void finishRecording(boolean cancel) {
        if (!session.recording(token)) return;
        if (session.finish(token,SystemClock.elapsedRealtime()-started,cancel)) decoding(token);
        else feedback(cancel?"取消":"太短");
    }

    private boolean touch(View view,MotionEvent e) {
        int action=e.getActionMasked();
        if (action==MotionEvent.ACTION_DOWN) {
            if (menu) { idle(); return true; }
            if (session.valid(token) && !gesture.tapping()) return true;
            if (!safe()) { unavailable(); return true; }
            ui.removeCallbacks(dim);
            ui.removeCallbacks(reset);
            tracking=true;
            x=e.getRawX(); y=e.getRawY(); dx=layout.x; dy=layout.y;
            if (gesture.down()==BallGesture.Action.ARM) {
                paint("按下",GREEN);
                ui.postDelayed(begin,200);
            } else paint("完成",GREEN);
        } else if (action==MotionEvent.ACTION_CANCEL || action==MotionEvent.ACTION_POINTER_DOWN) {
            if (tracking) feedback("取消");
        } else if (tracking && (action==MotionEvent.ACTION_MOVE || action==MotionEvent.ACTION_UP)) {
            int mx=Math.round(e.getRawX()-x), my=Math.round(e.getRawY()-y);
            boolean up=action==MotionEvent.ACTION_UP;
            boolean far=Math.hypot(mx,my)>Math.max(dp(this,14),ViewConfiguration.get(this).getScaledTouchSlop());
            discard=session.recording(token) && my < -dp(this,50);
            if (up) {
                tracking=false;
                ui.removeCallbacks(begin);
            }
            BallGesture.Action next=up?gesture.up(far,discard):gesture.move(far);
            switch (next) {
                case DRAG:
                case DROP:
                    ui.removeCallbacks(begin);
                    boolean drop=next==BallGesture.Action.DROP;
                    int left=dx+mx;
                    boolean right=left+layout.width/2>width()/2;
                    if (drop) left=right?width():0;
                    position(left,dy+my);
                    if (drop) {
                        getSharedPreferences("ball",0).edit().putInt("y",layout.y)
                                .putBoolean("right",right).putBoolean("center",false).apply();
                        abort(); idle();
                    }
                    wm.updateViewLayout(strip,layout);
                    break;
                case START_TAP: record(); break;
                case FINISH: finishRecording(false); break;
                case CANCEL: finishRecording(true); break;
                default:
                    if (discard) paint("取消",0xffa13b32);
            }
        }
        return true;
    }

    private void accessibleClick() {
        if (menu) { idle(); return; }
        if (gesture.tapping()) { finishRecording(false); return; }
        if (session.valid(token) || tracking) return;
        ui.removeCallbacks(dim);
        ui.removeCallbacks(reset);
        gesture.down();
        if (gesture.up(false,false)==BallGesture.Action.START_TAP) record();
    }

    private void feedback(String message) {
        abort();
        menu=false;
        side.setText("更多");
        ball.setContentDescription(message+"，轻点或按住说话");
        paint(message,INK);
        ui.postDelayed(reset,1400);
    }

    @Override public void level(long id,int millis,int peak) {
        if (session.recording(id) && !discard)
            ball.setText((gesture.tapping()?(Cloud.enabled()?"点传":"点停"):
                    Cloud.enabled()?"云端":"▂"+(peak>3500?"█":peak>500?"▅":"▂")+"▂")+"\n"+millis/1000+"s");
    }

    @Override public void decoding(long id) {
        if (!session.valid(id)) return;
        if (discard) { feedback("取消"); return; }
        tracking=false;
        gesture.cancel();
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
            Toast.makeText(this,"未能输入，点更多可复制上句",Toast.LENGTH_SHORT).show();
        }
    }

    @Override public void onAccessibilityEvent(AccessibilityEvent e) {}
    @Override public void onInterrupt() { abort(); idle(); }

    @Override public void onConfigurationChanged(android.content.res.Configuration config) {
        super.onConfigurationChanged(config);
        if (strip==null) return;
        abort();
        idle();
        restorePosition();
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
