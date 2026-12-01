package com.rikkei.ecommerce;

/**
 * Immutable product representation for the read-only demo catalogue.
 */
public record Product(long id, String name, double price) {
}
