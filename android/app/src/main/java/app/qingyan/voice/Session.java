package app.qingyan.voice;

/** A generation belongs to a single editor and may be delivered at most once. */
final class Session {
    private long generation;
    private boolean active, held;

    synchronized long start() {
        if (active) return -1;
        held = active = true;
        return ++generation;
    }

    synchronized boolean valid(long id) { return active && generation == id; }
    synchronized boolean recording(long id) { return valid(id) && held; }

    synchronized boolean finish(long id, long millis, boolean discard) {
        if (!recording(id)) return false;
        held = false;
        if (discard || millis < 160) cancel();
        return valid(id);
    }

    synchronized void cancel() { active = held = false; }

    synchronized boolean consume(long id) {
        if (!valid(id)) return false;
        cancel();
        return true;
    }

    static boolean sensitive(int type) {
        // InputType class + variation, excluding flags.
        int field = type & 0xfff;
        return field == 0 || field == 0x81 || field == 0x91 || field == 0xe1 || field == 0x12;
    }

    static String clean(String text) {
        return text.replaceAll("<\\|[^|]*\\|>", "").replaceAll("[\\s\\p{Cntrl}]+", " ").trim();
    }

    static boolean voiced(short[] samples, int count) {
        if (count < 2400) return false;
        int activeBlocks = 0;
        for (int start = 0; start + 320 <= count; start += 320) {
            long energy = 0;
            for (int i = start; i < start + 320; ++i) energy += samples[i] * samples[i];
            if (energy > 320 * 50 * 50 && ++activeBlocks >= 4) return true;
        }
        return false;
    }
}
