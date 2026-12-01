package com.rikkei.ecommerce;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Minimal standalone Spring Boot backend used only to demonstrate Prometheus
 * scrape troubleshooting. It has no database, no authentication and no
 * business logic beyond a small in-memory product catalogue.
 */
@SpringBootApplication
public class EcommerceBackendApplication {

    public static void main(String[] args) {
        SpringApplication.run(EcommerceBackendApplication.class, args);
    }
}
