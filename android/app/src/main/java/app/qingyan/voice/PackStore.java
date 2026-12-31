package app.qingyan.voice;

import java.io.*;
import java.nio.file.Files;
import java.security.*;
import java.util.*;
import static java.nio.charset.StandardCharsets.US_ASCII;

/** Data-only format. Each known engine uses fixed paths with bounded sizes. */
final class PackStore {
    static final String VERSION="0.7.0";
    static final long MAX_SIZE=1090519040L+2048;
    static final String[] FILES={"model.int8.onnx","tokens.txt"};
    static final String[] QWEN={"conv_frontend.onnx","encoder.int8.onnx","decoder.int8.onnx",
            "vocab.json","merges.txt","tokenizer_config.json","NOTICE.txt"};
    private static String[] names(String[] fields) throws IOException {
        if ("QYM1".equals(fields[0]) && "sv1".equals(fields[2])) return FILES;
        if ("QYM2".equals(fields[0]) && "qwen1".equals(fields[2])) return QWEN;
        throw new IOException();
    }
    final File root;
    final PublicKey key;
    PackStore(File root, PublicKey key) { this.root=root; this.key=key; }

    static String hex(byte[] digest) {
        StringBuilder out=new StringBuilder();
        for (byte b:digest) out.append(String.format(Locale.US,"%02x",b&255));
        return out.toString();
    }

    static void require(boolean valid) throws IOException {
        if (!valid) throw new IOException("模型包或签名无效");
    }

    static boolean valid(String name) {
        return name!=null && !name.equals("builtin") && name.matches("[a-z][a-z0-9-]{0,47}");
    }

    static long version(String s) throws IOException {
        require(s.matches("[0-9]{1,4}\\.[0-9]{1,4}\\.[0-9]{1,4}"));
        long n=0;
        for (String part:s.split("\\.")) n=n*10000+Integer.parseInt(part);
        return n;
    }

    static long size(String s,long max) throws IOException {
        require(s.matches("[0-9]{1,10}"));
        long n=Long.parseLong(s);
        require(n>0 && n<=max);
        return n;
    }

    private static String line(InputStream source) throws IOException {
        StringBuilder out=new StringBuilder();
        while (out.length()<1024) {
            int b=source.read();
            if (b==10) return out.toString();
            require(b>=32 && b<=126);
            out.append((char)b);
        }
        throw new IOException();
    }

    String[] read(InputStream source, File copy) throws IOException {
        String sig=line(source), data=line(source);
        try {
            Signature verifier=Signature.getInstance("SHA256withRSA");
            verifier.initVerify(key);
            verifier.update(data.getBytes(US_ASCII));
            require(verifier.verify(Base64.getDecoder().decode(sig)));
        } catch (GeneralSecurityException | IllegalArgumentException e) {
            throw new IOException(e);
        }
        if (copy!=null) Files.write(copy.toPath(),(sig+"\n"+data+"\n").getBytes(US_ASCII));
        return data.split("\\|",-1);
    }

    private String[] header(InputStream source, File copy) throws IOException {
        String[] fields=read(source,copy);
        require(fields.length>=4 && valid(fields[1]) && version(fields[3])<=version(VERSION));
        String[] files=names(fields);
        require(fields.length==4+2*files.length);
        long total=0;
        for (int i=0;i<files.length;i++) {
            total+=size(fields[4+2*i],files[i].endsWith(".onnx")?1073741824L:16777216);
            require(fields[5+2*i].matches("[a-f0-9]{64}"));
        }
        require(total<=MAX_SIZE-2048);
        return fields;
    }

    static MessageDigest sha() {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }

    static String transfer(InputStream source,OutputStream dest,long size) throws IOException {
        MessageDigest digest=sha();
        byte[] block=new byte[131072];
        while (size>0) {
            int n=source.read(block,0,(int)Math.min(size,block.length));
            require(n>0);
            digest.update(block,0,n);
            if (dest!=null) dest.write(block,0,n);
            size-=n;
        }
        return hex(digest.digest());
    }

    File verify(String id) throws IOException {
        require(valid(id));
        File dir=new File(root,id);
        require(!Files.isSymbolicLink(dir.toPath()));
        String[] fields;
        try (InputStream input=new BufferedInputStream(new FileInputStream(new File(dir,"manifest")))) {
            fields=header(input,null);
            require(input.read()==-1 && fields[1].equals(id));
        }
        String[] files=names(fields);
        String[] actual=dir.list();
        require(actual!=null && actual.length==files.length+1);
        for (int i=0;i<files.length;i++) {
            File item=new File(dir,files[i]);
            require(!Files.isSymbolicLink(item.toPath()));
            try (InputStream input=new FileInputStream(item)) {
                require(transfer(input,null,Long.parseLong(fields[4+2*i])).equals(fields[5+2*i]));
                require(input.read()==-1);
            }
        }
        return dir;
    }

    String[] installed() {
        String[] names=root.list((parent,id)-> valid(id) && new File(new File(parent,id),"manifest").isFile());
        if (names==null) return new String[0];
        Arrays.sort(names);
        return names;
    }

    private void clean(File dir) {
        if (Files.isSymbolicLink(dir.toPath())) { dir.delete(); return; }
        for (String name:FILES) new File(dir,name).delete();
        for (String name:QWEN) new File(dir,name).delete();
        new File(dir,"manifest").delete();
        dir.delete();
    }

    synchronized String install(InputStream source) throws IOException {
        require(root.isDirectory() || root.mkdirs());
        File stage=new File(root,".install");
        clean(stage);
        require(stage.mkdir());
        try {
            File manifest=new File(stage,"manifest");
            String[] fields=header(source,manifest);
            String[] files=names(fields);
            for (int i=0;i<files.length;i++) {
                try (FileOutputStream out=new FileOutputStream(new File(stage,files[i]))) {
                    require(transfer(source,out,Long.parseLong(fields[4+2*i])).equals(fields[5+2*i]));
                    out.getFD().sync();
                }
            }
            require(source.read()==-1);
            File dir=new File(root,fields[1]);
            if (dir.exists()) {
                try { verify(fields[1]); } catch(IOException damaged) { clean(dir); }
                if (dir.exists()) {
                    require(Arrays.equals(Files.readAllBytes(manifest.toPath()),
                            Files.readAllBytes(new File(dir,"manifest").toPath())));
                    return fields[1];
                }
            }
            require(stage.renameTo(dir));
            return fields[1];
        } finally { clean(stage); }
    }
}
