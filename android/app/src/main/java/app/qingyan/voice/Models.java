package app.qingyan.voice;

import android.app.Application;
import android.content.SharedPreferences;
import java.io.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;

public final class Models extends Application {
    static Models app;
    static SharedPreferences state;

    @Override public void onCreate() {
        super.onCreate();
        app=this;
        state=getSharedPreferences("models",MODE_PRIVATE);
    }

    static PackStore store() throws IOException {
        try (DataInputStream in=new DataInputStream(app.getAssets().open("verify.der"))) {
            byte[] der=new byte[in.available()];
            in.readFully(der);
            PublicKey key=KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(der));
            return new PackStore(new File(app.getNoBackupFilesDir(),"models"),key);
        } catch (GeneralSecurityException e) { throw new IOException(e); }
    }

    static String active() { return state.getString("active","builtin"); }
    static final String QWEN="qwen3-asr-06b-int8";
    static final String[] LANGUAGES={"auto","zh","yue"};
    static final String[] NAMES={"自动识别","中文（普通话 / 方言）","粤语"};
    static int language() {
        int value=state.getInt("language",0);
        return value>=0 && value<LANGUAGES.length?value:0;
    }
    static String mode() {
        if(Cloud.enabled()) return "云端轻量 · "+CloudAudio.MODELS[Cloud.index()].split("/")[1];
        return label(active());
    }
    static String label(String id) {
        if (id.equals(QWEN)) return "高精度 · Qwen3-ASR 0.6B";
        return id.equals("builtin")?"极速 · SenseVoice":id;
    }

    static void select(String id,int language) throws IOException {
        if (!state.edit().putString("active",id).putInt("language",language).remove("loading").commit()) throw new IOException();
    }
}
