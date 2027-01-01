package app.qingyan.voice;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.os.*;
import android.widget.Toast;

/** A user-started, time-limited session. AudioRecord only runs during a user-initiated turn. */
public final class ListeningService extends Service {
    static ListeningService active;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable timeout = this::end;
    private final BroadcastReceiver screen = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) { end(); }
    };

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public void onCreate() {
        super.onCreate();
        registerReceiver(screen, new IntentFilter(Intent.ACTION_SCREEN_OFF), RECEIVER_NOT_EXPORTED);
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if ("stop".equals(intent.getAction())) {
            end();
            return START_NOT_STICKY;
        }
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("ball","悬浮输入",NotificationManager.IMPORTANCE_LOW));
        PendingIntent stop = PendingIntent.getService(this,0,
                new Intent(this,ListeningService.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE);
        Notification notification = new Notification.Builder(this,"ball")
                .setSmallIcon(R.drawable.mark).setOngoing(true)
                .setContentTitle("轻言悬浮输入已开启")
                .setContentText("点击或按住悬浮球录音 · 点此关闭悬浮输入")
                .setContentIntent(stop).build();
        try {
            startForeground(30,notification,ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
            if (BallService.connected == null || getSystemService(KeyguardManager.class).isKeyguardLocked()) {
                end();
            } else {
                active = this;
                extend();
                BallService.connected.refresh();
                VoiceEngine.warm(getAssets());
            }
        } catch (RuntimeException e) {
            Toast.makeText(this,"无法开启，请检查麦克风与后台运行权限",Toast.LENGTH_LONG).show();
            end();
        }
        MainActivity.updateBall();
        return START_NOT_STICKY;
    }

    void extend() {
        ui.removeCallbacks(timeout);
        ui.postDelayed(timeout, 30 * 60_000L);
    }

    void end() {
        ui.removeCallbacks(timeout);
        if (active == this) {
            active = null;
            if (BallService.connected != null) BallService.connected.hide();
        }
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
        MainActivity.updateBall();
    }

    @Override public void onDestroy() {
        unregisterReceiver(screen);
        end();
        super.onDestroy();
    }
}
