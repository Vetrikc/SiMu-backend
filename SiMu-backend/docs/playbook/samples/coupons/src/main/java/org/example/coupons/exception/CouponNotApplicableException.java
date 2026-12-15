package org.example.coupons.exception;

public class CouponNotApplicableException extends RuntimeException {
    public CouponNotApplicableException(String code, String reason) {
        super("Coupon " + code + " cannot be applied: " + reason);
    }
}
