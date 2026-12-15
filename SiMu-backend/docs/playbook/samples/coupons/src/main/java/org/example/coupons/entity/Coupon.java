package org.example.coupons.entity;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "coupons")
public class Coupon {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 64)
    private String code;

    @Column(name = "discount_percent", nullable = false)
    private int discountPercent;

    @Column(name = "max_uses", nullable = false)
    private int maxUses;

    @Column(name = "used_count", nullable = false)
    private int usedCount;

    @Column(name = "valid_from", nullable = false)
    private Instant validFrom;

    @Column(name = "valid_until", nullable = false)
    private Instant validUntil;

    @Column(nullable = false)
    private boolean active = true;

    @Version
    private Long version;

    protected Coupon() {
    }

    public Coupon(String code, int discountPercent, int maxUses, Instant validFrom, Instant validUntil) {
        this.code = code;
        this.discountPercent = discountPercent;
        this.maxUses = maxUses;
        this.validFrom = validFrom;
        this.validUntil = validUntil;
    }

    public void disable() {
        this.active = false;
    }

    public boolean isApplicableAt(Instant moment) {
        return active
                && !moment.isBefore(validFrom)
                && !moment.isAfter(validUntil)
                && usedCount < maxUses;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public int getDiscountPercent() { return discountPercent; }
    public int getMaxUses() { return maxUses; }
    public int getUsedCount() { return usedCount; }
    public Instant getValidFrom() { return validFrom; }
    public Instant getValidUntil() { return validUntil; }
    public boolean isActive() { return active; }
}