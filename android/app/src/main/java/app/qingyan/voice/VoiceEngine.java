package app.qingyan.voice;

import android.content.res.AssetManager;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.Handler;
import android.os.Looper;
import com.k2fsa.sherpa.onnx.OfflineRecognizer;
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig;
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig;
import com.k2fsa.sherpa.onnx.OfflineStream;
import java.io.DataInputStream;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** One recognizer per process. No mic is opened while loading the model. */
final class VoiceEngine {
    static final int RATE = 16000, LIMIT = 20;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();
    private static OfflineRecognizer model;
    private static final Runnable UNLOAD = () -> WORK.execute(() -> {
        if (model != null) {
            model.release();
            model = null;
        }
    });

    interface Listener {
        void level(long token, int millis, int peak);
        void decoding(long token);
        void result(long token, String text, String error);
    }

    private static OfflineRecognizer load(AssetManager assets) {
        if (model != null) return model;
        OfflineRecognizerConfig config = new OfflineRecognizerConfig();
        OfflineSenseVoiceModelConfig sense = new OfflineSenseVoiceModelConfig();
        sense.setModel("model.int8.onnx");
        sense.setLanguage("auto");
        sense.setUseInverseTextNormalization(true);
        config.getModelConfig().setSenseVoice(sense);
        config.getModelConfig().setTokens("tokens.txt");
        config.getModelConfig().setNumThreads(3);
        config.getModelConfig().setDebug(false);
        model = new OfflineRecognizer(assets, config);
        return model;
    }

    private static void later() {
        UI.removeCallbacks(UNLOAD);
        UI.postDelayed(UNLOAD, 120000);
    }

    static void warm(AssetManager assets) {
        WORK.execute(() -> {
            try {
                load(assets);
            } catch (RuntimeException | LinkageError ignored) {
                // A failed warmup is retried and reported on the first request.
            } finally {
                later();
            }
        });
    }

    private static int capture(Session session, long token, short[] pcm, Listener listener) {
        int min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT);
        if (min <= 0) throw new IllegalStateException();
        AudioRecord mic = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(min, 8192));
        try {
            if (!session.recording(token)) return 0;
            mic.startRecording();
            if (mic.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING)
                throw new IllegalStateException();
            int count = 0;
            while (session.recording(token) && count < pcm.length) {
                int n = mic.read(pcm, count, Math.min(800, pcm.length - count));
                if (n <= 0) throw new IllegalStateException();
                int max = 0;
                for (int i = count; i < count+n; ++i) max = Math.max(max, Math.abs((int)pcm[i]));
                count += n;
                int peak = max, elapsed = count / 16;
                UI.post(() -> listener.level(token, elapsed, peak));
            }
            return count;
        } finally {
            try {
                if (mic.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) mic.stop();
            } finally {
                mic.release();
            }
        }
    }

    // The pinned mono PCM16/16 kHz sample has a standard 44-byte RIFF header.
    private static int sample(AssetManager assets, short[] pcm) throws java.io.IOException {
        try (InputStream raw = assets.open("test_wavs/zh.wav");
             DataInputStream file = new DataInputStream(raw)) {
            byte[] header = new byte[44];
            file.readFully(header);
            int bytes = ByteBuffer.wrap(header).order(ByteOrder.LITTLE_ENDIAN).getInt(40);
            if (bytes <= 0 || bytes > 2 * pcm.length) throw new java.io.IOException();
            byte[] body = new byte[bytes];
            file.readFully(body);
            ByteBuffer.wrap(body).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(pcm,0,bytes/2);
            return bytes/2;
        }
    }

    static void run(AssetManager assets, Session session, long token, boolean demo, Listener listener) {
        WORK.execute(() -> {
            if (!session.valid(token)) return;
            short[] pcm = new short[RATE * LIMIT];
            boolean captured = demo;
            try {
                int n = demo ? sample(assets, pcm) : capture(session, token, pcm, listener);
                if (!session.valid(token)) return;
                if (!demo && InputFixture.USE_SAMPLE && n >= RATE/3) n = sample(assets, pcm);
                captured = true;
                session.finish(token, n/16, false);
                UI.post(() -> listener.decoding(token));
                if (!Session.voiced(pcm, n)) {
                    UI.post(() -> listener.result(token, "", "没听清，请再试一次"));
                    return;
                }
                float[] floats = new float[n];
                for (int i=0; i<n; i++) floats[i] = pcm[i] / 32768f;
                OfflineRecognizer engine = load(assets);
                if (!session.valid(token)) return;
                OfflineStream stream = engine.createStream();
                try {
                    stream.acceptWaveform(floats, RATE);
                    engine.decode(stream);
                    String text = Session.clean(engine.getResult(stream).getText());
                    UI.post(() -> listener.result(token, text, text.isEmpty() ? "请靠近麦克风重试" : ""));
                } finally {
                    stream.release();
                }
            } catch (Exception | LinkageError e) {
                String message = captured ? "模型未能运行，请重新打开轻言" : "请检查麦克风权限或设备占用";
                UI.post(() -> listener.result(token, "", message));
            } finally {
                Arrays.fill(pcm, (short)0);
                later();
            }
        });
    }
}
