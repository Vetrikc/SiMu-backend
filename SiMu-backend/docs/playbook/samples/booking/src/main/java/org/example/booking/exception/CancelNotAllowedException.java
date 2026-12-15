package org.example.booking.exception;

public class CancelNotAllowedException extends RuntimeException {
    public CancelNotAllowedException(String message) {
        super(message);
    }
}
