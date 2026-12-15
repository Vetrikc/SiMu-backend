package org.example.booking.dto;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;

import java.time.Instant;

public record BookingRequest(
        @NotNull Long roomId,
        @NotNull Instant startsAt,
        @NotNull Instant endsAt) {

    @AssertTrue(message = "endsAt must be after startsAt")
    public boolean isIntervalValid() {
        return startsAt == null || endsAt == null || endsAt.isAfter(startsAt);
    }
}
