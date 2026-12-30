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
    static String label(String id) {
        if (id.equals("qwen3-asr-06b-int8")) return "Qwen3-ASR 0.6B · 增强";
        return id.equals("builtin")?"内置 SenseVoice":id;
    }

    static void select(String id) throws IOException {
        if (!state.edit().putString("active",id).remove("loading").commit()) throw new IOException();
    }
}
