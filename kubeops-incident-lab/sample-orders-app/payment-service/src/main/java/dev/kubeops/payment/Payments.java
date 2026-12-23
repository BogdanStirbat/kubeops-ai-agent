package dev.kubeops.payment;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Payments {

    private static final Logger log = LoggerFactory.getLogger(Payments.class);
    private final DataSource db;
    private final ObservationRegistry observations;
    private final long holdMs;

    public Payments(DataSource db, ObservationRegistry observations, @Value("${PAYMENT_DB_HOLD_MS:0}") long holdMs) {
        this.db = db;
        this.observations = observations;
        this.holdMs = holdMs;
        if (holdMs < 0 || holdMs > 6000) {
            throw new IllegalArgumentException("Invalid hold duration");
        }
    }

    public record PaymentRequest(String orderId, int amountCents) {}
    public record PaymentResult(boolean approved) {}

    @PostMapping("/payments")
    public PaymentResult authorize(@RequestBody PaymentRequest request) {
        if (request.orderId() == null || request.amountCents() <= 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid payment");
        }

        return Observation.createNotStarted("payment.db.checkout", observations).observe(() -> {
            try (Connection c = db.getConnection()) {
                if (holdMs > 0) {
                    log.warn("Holding database connection holdMs={}", holdMs);
                    try (PreparedStatement ps = c.prepareStatement("select pg_sleep(?)")) {
                        ps.setDouble(1, holdMs / 1000.0);
                        ps.execute();
                    }
                }
                try (PreparedStatement ps = c.prepareStatement("select 1 from payment_config where enabled = true")) {
                    try (var rs = ps.executeQuery()) {
                        boolean approved = rs.next();
                        log.info("Payment evaluated orderId={} approved={}", request.orderId(), approved);
                        return new PaymentResult(approved);
                    }
                }
            } catch (SQLException e) {
                log.error("Database connection or query failed orderId={}", request.orderId(), e);
                throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Payment database unavailable", e);
            }
        });
    }
}
