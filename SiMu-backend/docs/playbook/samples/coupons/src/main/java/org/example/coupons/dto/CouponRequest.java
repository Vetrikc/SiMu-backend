package org.example.coupons.dto;

import jakarta.validation.constraints.*;
import java.time.Instant;

public record CouponRequest(
        @NotBlank @Size(max = 64) String code,
        @Min(1) @Max(100) int discountPercent,
        @Min(1) int maxUses,
        @NotNull Instant validUntil) {
}
