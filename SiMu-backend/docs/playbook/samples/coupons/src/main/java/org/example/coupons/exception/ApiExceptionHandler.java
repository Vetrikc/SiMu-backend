package org.example.coupons.exception;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.time.Instant;
import java.util.Map;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(CouponNotFoundException.class)
    public ResponseEntity<Map<String, Object>> notFound(CouponNotFoundException e) {
        return body(HttpStatus.NOT_FOUND, e.getMessage(), "COUPON_NOT_FOUND");
    }

    @ExceptionHandler(CouponExhaustedException.class)
    public ResponseEntity<Map<String, Object>> exhausted(CouponExhaustedException e) {
        return body(HttpStatus.CONFLICT, e.getMessage(), "COUPON_EXHAUSTED");
    }

    @ExceptionHandler(AlreadyRedeemedException.class)
    public ResponseEntity<Map<String, Object>> already(AlreadyRedeemedException e) {
        return body(HttpStatus.CONFLICT, e.getMessage(), "COUPON_ALREADY_REDEEMED");
    }

    @ExceptionHandler(CouponNotApplicableException.class)
    public ResponseEntity<Map<String, Object>> notApplicable(CouponNotApplicableException e) {
        return body(HttpStatus.GONE, e.getMessage(), "COUPON_NOT_APPLICABLE");
    }

    private ResponseEntity<Map<String, Object>> body(HttpStatus status, String message, String code) {
        return ResponseEntity.status(status).body(Map.of(
                "timestamp", Instant.now().toString(),
                "status", status.value(),
                "message", message,
                "errorCode", code));
    }
}
