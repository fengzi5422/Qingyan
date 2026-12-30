package app.qingyan.voice;

final class BallPolicy {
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
