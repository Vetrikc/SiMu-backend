package org.example.booking.exception;

import java.time.Instant;

public class SlotTakenException extends RuntimeException {
    public SlotTakenException(Long roomId, Instant from, Instant to) {
        super("Room " + roomId + " is already booked from " + from + " to " + to);
    }
}
