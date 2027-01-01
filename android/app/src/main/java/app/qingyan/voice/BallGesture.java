package app.qingyan.voice;

/** One pointer sequence can start a hold OR a latched tap, never both. */
final class BallGesture {
    enum Action { NONE, ARM, DRAG, DROP, START_HOLD, START_TAP, CANCEL, FINISH }
    private enum State { IDLE, PENDING, DRAGGING, HOLD, TAP, STOPPING }
    private State state=State.IDLE;

    Action down() {
        if (state==State.TAP) state=State.STOPPING;
        else if (state==State.IDLE) {
            state=State.PENDING;
            return Action.ARM;
        }
        return Action.NONE;
    }

    Action hold() {
        if (state!=State.PENDING) return Action.NONE;
        state=State.HOLD;
        return Action.START_HOLD;
    }

    Action move(boolean far) {
        if (state==State.PENDING && far) state=State.DRAGGING;
        return state==State.DRAGGING ? Action.DRAG : Action.NONE;
    }

    Action up(boolean far,boolean discard) {
        if (move(far)==Action.DRAG) { cancel(); return Action.DROP; }
        if (state==State.PENDING) {
            state=State.TAP;
            return Action.START_TAP;
        }
        if (state==State.HOLD || state==State.STOPPING) {
            cancel();
            return discard?Action.CANCEL:Action.FINISH;
        }
        return Action.NONE;
    }

    boolean tapping() { return state==State.TAP || state==State.STOPPING; }
    void cancel() { state=State.IDLE; }
}
