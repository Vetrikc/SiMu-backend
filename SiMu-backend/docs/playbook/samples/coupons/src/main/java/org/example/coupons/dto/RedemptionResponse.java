package org.example.coupons.dto;

import java.time.Instant;

public record RedemptionResponse(String code, int discountPercent, Instant redeemedAt) {
}
