package dev.kubeops.order;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrdersTest {

    @Test
    void rejectsMissingPaymentUrl() {
        var error = assertThrows(IllegalStateException.class, () -> Orders.requireUrl(" ", "PAYMENT_URL"));
        assertTrue(error.getMessage().contains("PAYMENT_URL"));
    }

    @Test
    void acceptsConfiguredUrl() {
        assertEquals("http://payment-service:8080", Orders.requireUrl("http://payment-service:8080", "PAYMENT_URL"));
    }
}
