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

    static boolean speechText(String text) {
        String value=clean(text);
        String compact=value.replaceAll("[^\\p{L}\\p{N}]","");
        if(compact.isEmpty() || compact.matches("(?i)[哈呵嘻嘿]{3,}|(?:ha|he|hi){3,}")) return false;
        return !value.matches("(?i)[\\[【（(](笑声|笑聲|大笑|笑|laughter|laughing)[\\]】）)]\\s*[。.!！]?");
    }

    static boolean voiced(short[] samples, int count) {
        if(count<2400) return false;
        long[] levels=AudioFront.powers(samples,count);
        long floor=levels[levels.length/5], high=levels[levels.length-4];
        if(high<1.8*floor) {
            for(int i=0;i<count;i++) if(320L*samples[i]*samples[i]>9*floor) return false;
        }
        return high>Math.max(320*5*5,Math.min(320*50*50,5.76*floor));
    }

    static void boost(short[] samples,int count) {
        long[] sorted=AudioFront.powers(samples,count);
        if(sorted.length<4) return;
        long energy=0;
        for(int i=0;i<sorted.length-1;i++) energy+=sorted[i];
        if(energy==0) return;
        double gain=Math.min(48,393.216/Math.sqrt(energy/(320.0*(sorted.length-1))));
        if(gain<=1) return;
        int peak=0;
        for(int i=0;i<count;i++) peak=Math.max(peak,Math.abs((int)samples[i]));
        boolean limit=peak*gain>0.95*32768;
        for(int i=0;i<count;i++) {
            double y=samples[i]*gain/32768;
            if(limit && Math.abs(y)>0.85)
                y=Math.copySign(0.85+0.14*Math.tanh((Math.abs(y)-0.85)/0.14),y);
            samples[i]=(short)Math.round(y*32768);
        }
    }
}
