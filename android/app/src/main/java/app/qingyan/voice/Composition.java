package app.qingyan.voice;
final class Composition {
    private volatile long revision;
    private String owner;
    private long expires;

    void bind(String app,boolean sensitive) {
        if(sensitive || app==null || !app.equals(owner)) clear();
        owner=sensitive?null:app;
        revision++;
    }

    // Preserve only unfinished typing. Never carry a pending click into another editor.
    void pause(long now) {
        revision++;
        if(expires==0 && pending.length()!=0) expires=now+120000;
    }

    void resume(long now) {
        expire(now);
        expires=0;
        revision++;
    }

    void expire(long now) { if(expires>0 && now>=expires) clear(); }
    long ticket() { return revision; }
    boolean current(long value) { return value==ticket(); }
    private final StringBuilder pending=new StringBuilder();
    String code() { return pending.toString(); }
    void clear() { expires=0; pending.setLength(0); revision++; }

    void append(char key) {
        boolean digit=key>='2' && key<='9';
        if (!digit && (key<'a'||key>'z')) return;
        if (pending.length()<24) { pending.append(key); revision++; }
    }

    boolean backspace() {
        if (pending.length()==0) return false;
        pending.setLength(pending.length()-1);
        revision++;
        return true;
    }

    void accept(Pinyin.Pick pick) {
        pending.delete(0,pick.used);
        revision++;
    }
}
