package org.example.booking.exception;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.time.Instant;
import java.util.Map;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BookingNotFoundException.class)
    public ResponseEntity<Map<String, Object>> notFound(BookingNotFoundException e) {
        return body(HttpStatus.NOT_FOUND, e.getMessage(), "BOOKING_NOT_FOUND");
    }

    @ExceptionHandler(SlotTakenException.class)
    public ResponseEntity<Map<String, Object>> slotTaken(SlotTakenException e) {
        return body(HttpStatus.CONFLICT, e.getMessage(), "SLOT_TAKEN");
    }

    @ExceptionHandler(CancelNotAllowedException.class)
    public ResponseEntity<Map<String, Object>> cancelNotAllowed(CancelNotAllowedException e) {
        return body(HttpStatus.CONFLICT, e.getMessage(), "CANCEL_NOT_ALLOWED");
    }

    private ResponseEntity<Map<String, Object>> body(HttpStatus status, String message, String code) {
        return ResponseEntity.status(status).body(Map.of(
                "timestamp", Instant.now().toString(),
                "status", status.value(),
                "message", message,
                "errorCode", code));
    }
}
