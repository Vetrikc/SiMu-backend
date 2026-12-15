package org.example.coupons.dto;

import java.time.Instant;

public record CouponResponse(String code, int discountPercent, int maxUses, int usedCount,
                             Instant validUntil, boolean active) {
}
