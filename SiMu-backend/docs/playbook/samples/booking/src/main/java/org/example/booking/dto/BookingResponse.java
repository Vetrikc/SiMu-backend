package org.example.booking.dto;

import org.example.booking.entity.BookingStatus;

import java.time.Instant;

public record BookingResponse(
        Long id,
        Long roomId,
        Instant startsAt,
        Instant endsAt,
        BookingStatus status) {
}
