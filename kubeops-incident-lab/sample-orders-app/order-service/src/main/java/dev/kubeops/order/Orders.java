package dev.kubeops.order;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Orders {
    private static final Logger log = LoggerFactory.getLogger(Orders.class);
    private final RestClient inventory, payment;
    private final JdbcClient db;

    public Orders(RestClient.Builder builder, JdbcClient db,
                  @Value("${INVENTORY_URL:}") String inventoryUrl,
                  @Value("${PAYMENT_URL:}") String paymentUrl) {
        this.db = db;
        inventory = builder.clone().baseUrl(requireUrl(inventoryUrl, "INVENTORY_URL")).build();
        payment = builder.clone().baseUrl(requireUrl(paymentUrl, "PAYMENT_URL")).build();
    }

    static String requireUrl(String value, String name) {
        if (value == null || value.isBlank()) {
            log.error("Missing required configuration {}", name);
            throw new IllegalStateException("Missing required configuration " + name);
        }
        return value;
    }

    public record OrderRequest(String sku, int quantity) {}
    public record Availability(boolean available) {}
    public record PaymentRequest(String orderId, int amountCents) {}
    public record PaymentResult(boolean approved) {}
    public record OrderResult(String orderId, String status) {}

    @PostMapping("/orders")
    @ResponseStatus(HttpStatus.CREATED)
    public OrderResult create(@RequestBody OrderRequest request) {
        if (request.sku() == null || request.sku().isBlank() || request.quantity() < 1 || request.quantity() > 10) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid SKU or quantity");
        }

        String id = UUID.randomUUID().toString();
        Availability available = call(
            "inventory",
            () -> inventory.get()
                .uri("/inventory/{sku}?quantity={quantity}", request.sku(), request.quantity())
                .retrieve()
                .body(Availability.class)
        );

        if (!available.available()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Out of stock");
        }

        PaymentResult result = call(
            "payment",
            () -> payment.post()
                .uri("/payments")
                .body(new PaymentRequest(id, 1000 * request.quantity()))
                .retrieve()
                .body(PaymentResult.class)
        );

        if (!result.approved()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Payment declined");
        }

        try {
            db.sql("insert into orders(id, sku, quantity) values (:id, :sku, :qty)")
                .param("id", id)
                .param("sku", request.sku())
                .param("qty", request.quantity())
                .update();
        } catch (DataAccessException e) {
            log.error("Order persistence failed orderId={}", id, e);
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Order persistence unavailable", e);
        }
        log.info("Order accepted orderId={} sku={}", id, request.sku());
        return new OrderResult(id, "ACCEPTED");
    }

    private <T> T call(String dependency, java.util.function.Supplier<T> action) {
        try {
            T result = action.get();
            if (result == null) {
                throw new IllegalStateException("Empty dependency response");
            }
            return result;
        } catch (RestClientException | IllegalStateException e) {
            log.error("Dependency unavailable dependency={}", dependency, e);
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, dependency + " unavailable", e);
        }
    }
}
