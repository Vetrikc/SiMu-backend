package org.example.coupons.dto;

import java.util.List;

public record PageResponse<T>(List<T> items, Long nextCursor, boolean hasMore) {
}
