package org.example.coupons.entity;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "redemptions", uniqueConstraints =
        @UniqueConstraint(name = "uq_redemption_coupon_user", columnNames = {"coupon_id", "user_id"}))
public class Redemption {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "coupon_id", nullable = false)
    private Long couponId;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Column(name = "redeemed_at", nullable = false)
    private Instant redeemedAt;

    protected Redemption() {
    }

    public Redemption(Long couponId, Long userId, Instant redeemedAt) {
        this.couponId = couponId;
        this.userId = userId;
        this.redeemedAt = redeemedAt;
    }

    public Long getId() { return id; }
}
