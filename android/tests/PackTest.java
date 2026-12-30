package app.qingyan.voice;

import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.Base64;
import static java.nio.charset.StandardCharsets.US_ASCII;

public final class PackTest {
    static byte[] signed(KeyPair key,String message) throws Exception {
        Signature signature=Signature.getInstance("SHA256withRSA");
        signature.initSign(key.getPrivate());
        signature.update(message.getBytes(US_ASCII));
        return (Base64.getEncoder().encodeToString(signature.sign())+"\n"+message+"\n").getBytes(US_ASCII);
    }
    public static void main(String[] args) throws Exception {
        Path root=Files.createTempDirectory("qingyan-test");
        KeyPairGenerator gen=KeyPairGenerator.getInstance("RSA");
        gen.initialize(3072);
        KeyPair key=gen.generateKeyPair();
        PackStore store=new PackStore(root.toFile(),key.getPublic());
        String digest=PackStore.hex(MessageDigest.getInstance("SHA-256").digest(new byte[]{97}));
        String body="QYM1|example-1|sv1|0.4.0|1|"+digest+"|1|"+digest;
        for (String bad:new String[]{body.replace("example-1","../bad"),body.replace("sv1","unknown"),
                body.replace("0.4.0","9.0.0"),body.replace("example-1","builtin"),body.replace("|1|","|0|")}) {
            try {
                store.install(new SequenceInputStream(new ByteArrayInputStream(signed(key,bad)),
                        new ByteArrayInputStream(new byte[]{97,97})));
                throw new AssertionError();
            } catch(IOException expected) {}
        }
        for (byte[] data:new byte[][]{{},{97},{97,98},{97,97,97}}) {
            try {
                store.install(new SequenceInputStream(new ByteArrayInputStream(signed(key,body)),
                        new ByteArrayInputStream(data)));
                throw new AssertionError();
            } catch(IOException expected) {}
        }
        assert store.installed().length==0;
        String name=store.install(new SequenceInputStream(new ByteArrayInputStream(signed(key,body)),
                new ByteArrayInputStream(new byte[]{97,97})));
        assert name.equals("example-1");
        assert store.installed().length==1;
        File model=store.verify(name);
        Files.write(model.toPath().resolve("tokens.txt"),new byte[]{98});
        try { store.verify(name); throw new AssertionError(); } catch(IOException expected) {}
        System.out.println("PASS: signed packages, versions, allowed paths, corruption and truncation");
    }
}
