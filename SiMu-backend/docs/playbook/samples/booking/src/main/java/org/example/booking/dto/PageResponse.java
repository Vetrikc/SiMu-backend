package org.example.booking.dto;

import java.util.List;

public record PageResponse<T>(List<T> items, String nextCursor, boolean hasMore) {
}
