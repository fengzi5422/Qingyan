package app.qingyan.voice;

final class BallPolicy {
    static int position(int wanted,int width,int size,int inset) {
        int room=Math.max(0,width-size), margin=Math.min(inset,room/2);
        return Math.max(margin,Math.min(room-margin,wanted));
    }
    static boolean cursorChanged(int a,int b,int c,int d) { return a!=c || b!=d; }
    final Session session = new Session();
    private boolean editable;

    void editor(boolean connected, int type) {
        session.cancel();
        editable = connected && !Session.sensitive(type);
    }

    void moved() { session.cancel(); }
    boolean ready() { return editable; }

    boolean deliver(long token, boolean stillConnected) {
        return session.consume(token) && editable && stillConnected;
    }
}
