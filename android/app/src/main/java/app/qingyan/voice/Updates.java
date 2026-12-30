package app.qingyan.voice;

import static app.qingyan.voice.PackStore.*;
import java.io.*;
import java.net.*;
import java.util.Arrays;
import java.util.function.*;
import javax.net.ssl.HttpsURLConnection;

/** All network operations are explicit HTTPS GETs with fixed GitHub destinations. */
final class Updates {
    static final String BASE="https://github.com/fengzi5422/Qingyan/releases";
    static final String FEED="https://raw.githubusercontent.com/fengzi5422/Qingyan/main/updates/stable.txt";
    final String app,id,hash,tag;
    final long bytes;
    final boolean compatible,upgrade;
    final PackStore store;

    Updates(PackStore store, InputStream in) throws IOException {
        this.store=store;
        String[] fields=store.read(in,null);
        require(fields.length==7 && fields[0].equals("QYF1") && in.read()==-1);
        app=fields[1]; id=fields[2]; hash=fields[4]; tag=fields[5];
        upgrade=version(app)>version(VERSION);
        compatible=version(fields[6])<=version(VERSION);
        require(valid(id) && hash.matches("[a-f0-9]{64}"));
        require(tag.equals("v"+app) || tag.equals("models-"+id));
        bytes=size(fields[3],MAX_SIZE);
    }

    private static HttpsURLConnection fetch(String address,long start) throws IOException {
        URL url=new URL(address);
        for(int hop=0;hop<5;hop++) {
            require(url.getProtocol().equals("https") && Arrays.asList("github.com",
                    "release-assets.githubusercontent.com","objects.githubusercontent.com",
                    "github-releases.githubusercontent.com","raw.githubusercontent.com").contains(url.getHost()));
            HttpsURLConnection conn=(HttpsURLConnection)url.openConnection();
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(25000);
            conn.setRequestProperty("Accept-Encoding","identity");
            conn.setRequestProperty("User-Agent","Qingyan-Updater");
            if(start>0) conn.setRequestProperty("Range","bytes="+start+"-");
            int code=conn.getResponseCode();
            if(code==200 || code==206) return conn;
            String location=conn.getHeaderField("Location");
            conn.disconnect();
            require(code>=300 && code<400 && location!=null);
            url=new URL(url,location);
        }
        throw new IOException();
    }

    static Updates check(PackStore store) throws IOException {
        HttpsURLConnection conn=fetch(FEED,0);
        try(InputStream source=new BufferedInputStream(conn.getInputStream())) {
            return new Updates(store,source);
        } finally { conn.disconnect(); }
    }

    String download(IntConsumer progress,BooleanSupplier cancelled) throws IOException {
        require(compatible);
        require(store.root.isDirectory() || store.root.mkdirs());
        File part=new File(store.root,hash+".part");
        if (part.length()>bytes) require(part.delete());
        long n=part.length();
        if (n<bytes) {
            HttpsURLConnection conn=fetch(BASE+"/download/"+tag+"/"+id+".qymodel",n);
            try (InputStream source=conn.getInputStream()) {
                if (conn.getResponseCode()==200) n=0;
                else require(("bytes "+n+"-"+(bytes-1)+"/"+bytes).equals(conn.getHeaderField("Content-Range")));
                try(FileOutputStream out=new FileOutputStream(part,n>0)) {
                    byte[] buf=new byte[131072];
                    int last=-1;
                    while(n<bytes) {
                        if (cancelled.getAsBoolean()) throw new InterruptedIOException();
                        int count=source.read(buf,0,(int)Math.min(buf.length,bytes-n));
                        require(count>0);
                        out.write(buf,0,count);
                        n+=count;
                        int value=(int)(n*100/bytes);
                        if(value!=last) progress.accept(last=value);
                    }
                    require(source.read()==-1);
                }
            } finally { conn.disconnect(); }
        }
        boolean verified;
        try (InputStream source=new FileInputStream(part)) { verified=transfer(source,null,bytes).equals(hash); }
        if(!verified) { part.delete(); throw new IOException(); }
        String result;
        try(InputStream source=new BufferedInputStream(new FileInputStream(part))) {
            result=store.install(source);
        }
        part.delete();
        return result;
    }
}
