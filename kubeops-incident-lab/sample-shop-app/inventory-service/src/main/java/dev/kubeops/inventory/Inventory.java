package dev.kubeops.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;

@RestController
public class Inventory {
    private static final Logger log = LoggerFactory.getLogger(Inventory.class);
    private final JdbcClient db;
    private final ObservationRegistry observations;
    private final long delayMs;

    public Inventory(JdbcClient db, ObservationRegistry observations,
                     @Value("${INVENTORY_DELAY_MS:0}") long delayMs) {
        this.db = db; this.observations = observations; this.delayMs = delayMs;
        if (delayMs < 0 || delayMs > 5000) throw new IllegalArgumentException("Invalid inventory delay");
    }

    public record Availability(boolean available) {}

    @GetMapping("/inventory/{sku}")
    public Availability check(@PathVariable String sku, @RequestParam int quantity) {
        return Observation.createNotStarted("inventory.lookup", observations).observe(() -> {
            if (delayMs > 0) {
                log.warn("Inventory lookup delayed delayMs={}", delayMs);
                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
            }
            int stock = db.sql("select stock from inventory where sku = :sku")
                .param("sku", sku)
                .query(Integer.class)
                .optional()
                .orElse(0);
            log.info("Inventory checked sku={}", sku);
            return new Availability(quantity > 0 && stock >= quantity);
        });
    }
}
