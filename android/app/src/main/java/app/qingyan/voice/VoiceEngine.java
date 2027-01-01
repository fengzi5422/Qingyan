package app.qingyan.voice;

import android.content.res.AssetManager;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.Handler;
import android.os.Looper;
import com.k2fsa.sherpa.onnx.AudioEvent;
import com.k2fsa.sherpa.onnx.AudioTagging;
import com.k2fsa.sherpa.onnx.AudioTaggingConfig;
import com.k2fsa.sherpa.onnx.OfflineRecognizer;
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig;
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig;
import com.k2fsa.sherpa.onnx.OfflineQwen3AsrModelConfig;
import com.k2fsa.sherpa.onnx.OfflineStream;
import java.io.DataInputStream;
import java.io.File;
import java.io.IOException;
import java.util.function.Consumer;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;

/** All inference runs on WORK. A single local recognizer is kept warm. */
final class VoiceEngine {
    static final int RATE = 16000, LIMIT = 20;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final VoiceQueue QUEUE = new VoiceQueue();
    private static final ExecutorService WORK = QUEUE.work;
    private static OfflineRecognizer model;
    private static AudioTagging classifier;

    private static boolean pureLaughter(AssetManager assets, short[] pcm, int n) {
        int parts=AudioFront.parts(n);
        if(parts==0) return false;
        try {
            if(classifier==null) {
                AudioTaggingConfig config=new AudioTaggingConfig();
                config.getModel().setCed("ced/model.int8.onnx");
                config.getModel().setNumThreads(2);
                config.getModel().setDebug(false);
                config.setLabels("ced/class_labels_indices.csv");
                config.setTopK(32);
                classifier=new AudioTagging(assets,config);
            }
            for(int p=0;p<parts;p++) {
                int start=p*n/parts,end=(p+1)*n/parts;
                float[] x=new float[end-start];
                OfflineStream stream=classifier.createStream();
                try {
                    for(int i=start;i<end;i++) x[i-start]=pcm[i]/32768f;
                    stream.acceptWaveform(x,RATE);
                    double voice=0,laugh=0;
                    for(AudioEvent event:classifier.compute(stream,32)) {
                        int i=event.getIndex();
                        if((i>=0 && i<=5) || i==15) voice=Math.max(voice,event.getProb());
                        if(i>=16 && i<=21) laugh=Math.max(laugh,event.getProb());
                    }
                    if(!AudioFront.onlyLaugh(laugh,voice)) return false;
                } finally {
                    Arrays.fill(x,0);
                    stream.release();
                }
            }
            return true;
        } catch(RuntimeException | LinkageError e) {
            return false;
        }
    }

    private static void clearModels() {
        if (model!=null) { model.release(); model=null; }
        if(classifier!=null) { classifier.release(); classifier=null; }
    }
    private static final Runnable UNLOAD = () -> WORK.execute(() -> {
        clearModels();
    });

    interface Listener {
        void level(long token, int millis, int peak);
        void decoding(long token);
        void result(long token, String text, String error);
    }

    private static OfflineRecognizer create(AssetManager assets, File folder, int language) {
        String prefix=folder==null?"":folder.getAbsolutePath()+File.separator;
        OfflineRecognizerConfig config = new OfflineRecognizerConfig();
        if (folder!=null && new File(folder,"conv_frontend.onnx").isFile()) {
            android.app.ActivityManager.MemoryInfo info=new android.app.ActivityManager.MemoryInfo();
            Models.app.getSystemService(android.app.ActivityManager.class).getMemoryInfo(info);
            if (info.lowMemory || info.availMem<2100L*1024*1024) throw new IllegalStateException();
            OfflineQwen3AsrModelConfig qwen=new OfflineQwen3AsrModelConfig();
            qwen.setConvFrontend(prefix+"conv_frontend.onnx");
            qwen.setEncoder(prefix+"encoder.int8.onnx");
            qwen.setDecoder(prefix+"decoder.int8.onnx");
            qwen.setTokenizer(folder.getAbsolutePath());
            qwen.setMaxTotalLen(512);
            qwen.setMaxNewTokens(128);
            qwen.setTemperature(0.000001f);
            config.getFeatConfig().setFeatureDim(128);
            config.getModelConfig().setQwen3Asr(qwen);
            config.getModelConfig().setNumThreads(3);
            config.getModelConfig().setDebug(false);
            return new OfflineRecognizer(null,config);
        }
        OfflineSenseVoiceModelConfig sense = new OfflineSenseVoiceModelConfig();
        sense.setModel(prefix+"model.int8.onnx");
        sense.setLanguage(Models.LANGUAGES[language]);
        sense.setUseInverseTextNormalization(true);
        config.getModelConfig().setSenseVoice(sense);
        config.getModelConfig().setTokens(prefix+"tokens.txt");
        config.getModelConfig().setNumThreads(3);
        config.getModelConfig().setDebug(false);
        return new OfflineRecognizer(folder==null?assets:null, config);
    }

    private static OfflineRecognizer load(AssetManager assets) {
        if (model!=null) return model;
        String id=Models.active();
        if (!"builtin".equals(id)) {
            try {
                if (Models.state.contains("loading")) throw new IOException();
                File folder=Models.store().verify(id);
                if (!Models.state.edit().putString("loading",id).commit()) throw new IOException();
                model=create(assets,folder,Models.language());
                Models.state.edit().remove("loading").apply();
            } catch (Exception | LinkageError e) {
                clearModels();
                Models.state.edit().putString("active","builtin").remove("loading").apply();
                UI.post(()->android.widget.Toast.makeText(Models.app,"外部模型不可用，已回退到内置模型",
                        android.widget.Toast.LENGTH_LONG).show());
            }
        }
        if (model==null) model=create(assets,null,Models.language());
        return model;
    }

    static void switchTo(String id,int language,Consumer<Boolean> done) {
        WORK.execute(()->{
            OfflineRecognizer candidate=null;
            boolean ok=false;
            try {
                AssetManager assets=Models.app.getAssets();
                File folder="builtin".equals(id)?null:Models.store().verify(id);
                clearModels();
                candidate=create(assets,folder,language);
                short[] pcm=new short[RATE*LIMIT];
                int n=sample(assets,pcm);
                if (decode(candidate,pcm,n).isEmpty()) throw new IOException();
                Models.select(id,language);
                model=candidate;
                ok=true;
            } catch(Exception | LinkageError e) {
                if(candidate!=null) candidate.release();
                if(model==null) clearModels();
            } finally {
                boolean success=ok;
                UI.post(()->done.accept(success));
                later();
            }
        });
    }

    private static String decode(OfflineRecognizer recognizer,short[] pcm,int n) {
        float[] samples=new float[n];
        for(int i=0;i<n;i++) samples[i]=pcm[i]/32768f;
        try {
            return infer(recognizer,samples);
        } finally {
            Arrays.fill(samples,0);
        }
    }

    private static String infer(OfflineRecognizer recognizer,float[] samples) {
        OfflineStream stream=recognizer.createStream();
        try {
            stream.acceptWaveform(samples,RATE);
            recognizer.decode(stream);
            String text=Session.clean(recognizer.getResult(stream).getText());
            return Session.speechText(text)?text:"";
        } finally {
            stream.release();
        }
    }

    private static void later() {
        UI.removeCallbacks(UNLOAD);
        UI.postDelayed(UNLOAD, 120000);
    }

    static void warm(AssetManager assets) {
        if (Cloud.enabled()) { UNLOAD.run(); return; }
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
        if (!session.recording(token)) return 0;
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
        String route=demo ? "" : Cloud.snapshot();
        QUEUE.mic.execute(() -> {
            if (!session.valid(token)) return;
            short[] pcm = new short[RATE * LIMIT];
            boolean handedOff=false;
            try {
                int count=demo ? sample(assets,pcm) : capture(session,token,pcm,listener);
                if (!session.valid(token)) return;
                if (!route.isEmpty() && session.recording(token)) {
                    session.finish(token,count/16,false);
                    UI.post(()->listener.result(token,"","已到时限，未上传录音"));
                    return;
                }
                session.finish(token,count/16,false);
                if (!session.valid(token)) return;
                if (!demo && InputFixture.USE_SAMPLE && count>=RATE/3) count=sample(assets,pcm);
                final int n=count;
                UI.post(()->listener.decoding(token));
                WORK.execute(()->process(assets,session,token,listener,route,pcm,n));
                handedOff=true;
            } catch (Exception | LinkageError e) {
                UI.post(()->listener.result(token,"",demo?"样本不可用":"请检查麦克风权限或设备占用"));
            } finally {
                if(!handedOff) Arrays.fill(pcm,(short)0);
            }
        });
    }

    private static void process(AssetManager assets,Session session,long token,Listener listener,
                                String route,short[] pcm,int n) {
        try {
            if (!session.valid(token)) return;
            if (!Session.voiced(pcm, n)) {
                UI.post(() -> listener.result(token, "", "没听清，请再试一次"));
                return;
            }
            AudioFront.prepare(pcm,n);
            if (pureLaughter(assets,pcm,n)) {
                UI.post(()->listener.result(token,"","只听到笑声，未输入"));
                return;
            }
            if (!session.valid(token)) return;
            if (!route.isEmpty()) {
                try {
                    String cloudText=Cloud.transcribe(route,pcm,n,()->session.valid(token));
                    UI.post(()->listener.result(token,route.equals(Cloud.snapshot())?cloudText:"",
                            !route.equals(Cloud.snapshot())?"设置已改变，已取消":cloudText.isEmpty()?"未听清":""));
                    return;
                } catch(Exception e) {
                    if (!session.valid(token)) return;
                    if (!route.equals(Cloud.snapshot()) || !Cloud.fallback()) {
                        UI.post(()->listener.result(token,"","云端不可用，请检查网络、密钥或余额"));
                        return;
                    }
                    UI.post(()->android.widget.Toast.makeText(Models.app,"云端不可用，改用本机识别",android.widget.Toast.LENGTH_SHORT).show());
                }
            }
            OfflineRecognizer engine = load(assets);
            if (!session.valid(token)) return;
            String text=decode(engine,pcm,n);
            UI.post(() -> listener.result(token, text, text.isEmpty() ? "请靠近麦克风重试" : ""));
        } catch (Exception | LinkageError e) {
            UI.post(() -> listener.result(token,"","模型未能运行，请重新打开轻言"));
        } finally {
            Arrays.fill(pcm, (short)0);
            later();
        }
    }
}
