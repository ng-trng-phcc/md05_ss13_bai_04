package com.rikkei.ecommerce;

import java.util.List;
import java.util.Optional;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Read-only REST API. There is deliberately no custom /metrics route:
 * Prometheus exposition is provided solely by Spring Boot Actuator at
 * /actuator/prometheus.
 */
@RestController
@RequestMapping("/api/products")
public class ProductController {

    private static final List<Product> PRODUCTS = List.of(
            new Product(1L, "Laptop", 999.99),
            new Product(2L, "Mouse", 19.50),
            new Product(3L, "Keyboard", 49.00),
            new Product(4L, "Monitor", 189.75)
    );

    @GetMapping
    public List<Product> all() {
        return PRODUCTS;
    }

    @GetMapping("/{id}")
    public ResponseEntity<Product> one(@PathVariable long id) {
        Optional<Product> match = PRODUCTS.stream()
                .filter(product -> product.id() == id)
                .findFirst();
        return match.map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
