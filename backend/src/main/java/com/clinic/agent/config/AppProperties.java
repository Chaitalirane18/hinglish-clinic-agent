package com.clinic.agent.config;

import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app")
public record AppProperties(
        String timezone,
        Jwt jwt,
        Ai ai,
        int slotHoldSeconds,
        List<String> corsAllowedOrigins,
        Clinic clinic) {
    public record Jwt(String secret, int expiryMinutes) {}

    public record Ai(String baseUrl, int connectTimeoutMs, int readTimeoutMs) {}

    public record Clinic(String name, String address) {}
}
