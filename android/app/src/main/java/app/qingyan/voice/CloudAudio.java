package app.qingyan.voice;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.io.ByteArrayOutputStream;
import java.io.IOException;

/** Only a fixed model name and the captured PCM go into the request. */
final class CloudAudio {
    // Keep stored 0.6.0 model indices stable.
    static final int DEFAULT=1;
    static final String[] MODELS={"FunAudioLLM/SenseVoiceSmall","TeleAI/TeleSpeechASR"};

    static boolean validKey(String key) {
        return key!=null && key.matches("[!-~]{1,512}");
    }

    static byte[] wav(short[] samples,int n) {
        ByteBuffer data=ByteBuffer.allocate(44+2*n).order(ByteOrder.LITTLE_ENDIAN);
        data.putInt(0x46464952).putInt(36+2*n).putInt(0x45564157).putInt(0x20746d66);
        data.putInt(16).putShort((short)1).putShort((short)1).putInt(16000).putInt(32000);
        data.putShort((short)2).putShort((short)16).putInt(0x61746164).putInt(2*n);
        data.asShortBuffer().put(samples,0,n);
        return data.array();
    }

    static byte[] multipart(String boundary,int model,short[] samples,int n) throws IOException {
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        out.write(("--"+boundary+"\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n"+
                MODELS[model]+"\r\n--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; "+
                "filename=\"speech.wav\"\r\nContent-Type: audio/wav\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
        out.write(wav(samples,n));
        out.write(("\r\n--"+boundary+"--\r\n").getBytes(StandardCharsets.US_ASCII));
        return out.toByteArray();
    }
}
