package app.qingyan.voice;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import org.json.JSONObject;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import javax.net.ssl.HttpsURLConnection;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.UUID;
import java.util.function.BooleanSupplier;

/** Each recording snapshots the explicit opt-in. A mode change invalidates pending uploads. */
final class Cloud {
    private static final String ALIAS="qingyan-siliconflow-1";
    private static final String ENDPOINT="https://api.siliconflow.cn/v1/audio/transcriptions";
    private static SharedPreferences prefs() {
        return Models.app.getSharedPreferences("siliconflow",Context.MODE_PRIVATE);
    }

    static String snapshot() { return prefs().getString("id",""); }
    static boolean enabled() { return !snapshot().isEmpty(); }
    static int index() { return prefs().getInt("index",CloudAudio.DEFAULT); }
    static boolean fallback() { return prefs().getBoolean("fallback",false); }
    static boolean wifiOnly() { return prefs().getBoolean("wifi",true); }

    private static SecretKey secret(boolean create) throws Exception {
        KeyStore keys=KeyStore.getInstance("AndroidKeyStore");
        keys.load(null);
        if (keys.containsAlias(ALIAS)) return (SecretKey)keys.getKey(ALIAS,null);
        if (!create) throw new IOException();
        KeyGenerator generator=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }

    static synchronized void enable(String key,int index,boolean fallback,boolean wifi) throws Exception {
        if (key.isEmpty() && enabled()) key=readKey();
        if (!CloudAudio.validKey(key) || index<0 || index>=CloudAudio.MODELS.length)
            throw new IllegalArgumentException();
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE,secret(true));
        byte[] sealed=cipher.doFinal(key.getBytes(StandardCharsets.US_ASCII));
        if (!prefs().edit().putString("id",UUID.randomUUID().toString())
                .putString("sealed",Base64.encodeToString(sealed,Base64.NO_WRAP))
                .putString("iv",Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP))
                .putInt("index",index).putBoolean("wifi",wifi).putBoolean("fallback",fallback).commit()) {
            prefs().edit().clear().apply();
            throw new IOException();
        }
    }

    static synchronized void disable() throws IOException {
        if (!prefs().edit().clear().commit()) throw new IOException();
    }

    private static String readKey() throws Exception {
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,secret(false),
                new GCMParameterSpec(128,Base64.decode(prefs().getString("iv",""),Base64.NO_WRAP)));
        byte[] key=cipher.doFinal(Base64.decode(prefs().getString("sealed",""),Base64.NO_WRAP));
        return new String(key,StandardCharsets.US_ASCII);
    }

    private static boolean wifiConnected() {
        ConnectivityManager manager=Models.app.getSystemService(ConnectivityManager.class);
        NetworkCapabilities caps=manager.getNetworkCapabilities(manager.getActiveNetwork());
        return caps!=null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI);
    }

    static String transcribe(String id,short[] pcm,int n,BooleanSupplier valid) throws Exception {
        if (id.isEmpty() || !id.equals(snapshot()) || !valid.getAsBoolean()) throw new IOException();
        if (wifiOnly() && !wifiConnected()) throw new IOException();
        String boundary=UUID.randomUUID().toString();
        byte[] data=CloudAudio.multipart(boundary,index(),pcm,n);
        HttpsURLConnection request=(HttpsURLConnection)new URL(ENDPOINT).openConnection();
        try {
            request.setConnectTimeout(10000);
            request.setReadTimeout(20000);
            request.setUseCaches(false);
            request.setInstanceFollowRedirects(false);
            request.setRequestMethod("POST");
            request.setDoOutput(true);
            request.setFixedLengthStreamingMode(data.length);
            request.setRequestProperty("Authorization","Bearer "+readKey());
            request.setRequestProperty("Content-Type","multipart/form-data; boundary="+boundary);
            if (!valid.getAsBoolean() || !id.equals(snapshot())) throw new IOException();
            try (OutputStream out=request.getOutputStream()) {
                if (!valid.getAsBoolean() || !id.equals(snapshot())) throw new IOException();
                out.write(data);
            }
            if (request.getResponseCode()!=200) throw new IOException();
            try (InputStream stream=request.getInputStream()) {
                ByteArrayOutputStream output=new ByteArrayOutputStream();
                byte[] buf=new byte[4096];
                int count;
                while ((count=stream.read(buf))!=-1) {
                    if (output.size()+count>65536) throw new IOException();
                    output.write(buf,0,count);
                }
                Object text=new JSONObject(output.toString("UTF-8")).get("text");
                if (!(text instanceof String)) throw new IOException();
                return Session.speechText((String)text)?Session.clean((String)text):"";
            }
        } finally {
            java.util.Arrays.fill(data,(byte)0);
            request.disconnect();
        }
    }
}
