package dev.kubeops.inventory;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class MemoryFault {
    private static final Logger log = LoggerFactory.getLogger(MemoryFault.class);
    private final boolean enabled;

    MemoryFault(@Value("${LAB_OOM:false}") boolean enabled) {
        this.enabled = enabled;
    }

    @EventListener(ApplicationReadyEvent.class)
    void start() {
        if (!enabled) return;

        Thread.ofPlatform().daemon().name("lab-memory-fault").start(() -> {
            var retained = new ArrayList<ByteBuffer>();
            try {
                Thread.sleep(8000);
                // Bounded by the container limit first; native buffers avoid Java heap OOME.
                for (int i = 0; i < 48; i++) {
                    var buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
                    for (int page = 0; page < buffer.capacity(); page += 4096) {
                        buffer.put(page, (byte) 1);
                    }
                    retained.add(buffer);
                    log.warn("Native memory retained MiB={}", retained.size() * 16);
                    Thread.sleep(200);
                }
                Thread.sleep(60000);
                java.lang.ref.Reference.reachabilityFence(retained);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
    }
}
