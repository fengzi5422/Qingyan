package app.qingyan.voice;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class VoiceQueue {
    final ExecutorService work=Executors.newSingleThreadExecutor();
    // Warmup and inference must not delay microphone start or hold the device open.
    final ExecutorService mic=Executors.newSingleThreadExecutor();
}
