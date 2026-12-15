package org.example.coupons.exception;

public class AlreadyRedeemedException extends RuntimeException {
    public AlreadyRedeemedException(String code) {
        super("Coupon " + code + " is already redeemed by this user");
    }
}
