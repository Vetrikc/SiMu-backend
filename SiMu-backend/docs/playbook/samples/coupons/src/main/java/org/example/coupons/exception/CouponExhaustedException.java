package org.example.coupons.exception;

public class CouponExhaustedException extends RuntimeException {
    public CouponExhaustedException(String code) {
        super("Coupon " + code + " has no uses left");
    }
}
