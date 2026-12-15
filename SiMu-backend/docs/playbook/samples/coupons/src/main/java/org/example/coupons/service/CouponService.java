package org.example.coupons.service;

import org.example.coupons.dto.CouponRequest;
import org.example.coupons.dto.CouponResponse;
import org.example.coupons.dto.PageResponse;
import org.example.coupons.dto.RedemptionResponse;
import org.example.coupons.entity.Coupon;
import org.example.coupons.entity.Redemption;
import org.example.coupons.exception.AlreadyRedeemedException;
import org.example.coupons.exception.CouponExhaustedException;
import org.example.coupons.exception.CouponNotApplicableException;
import org.example.coupons.exception.CouponNotFoundException;
import org.example.coupons.repository.CouponRepository;
import org.example.coupons.repository.RedemptionRepository;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.List;

@Service
public class CouponService {

    private final CouponRepository coupons;
    private final RedemptionRepository redemptions;

    public CouponService(CouponRepository coupons, RedemptionRepository redemptions) {
        this.coupons = coupons;
        this.redemptions = redemptions;
    }

    @Transactional
    public RedemptionResponse redeem(Long userId, String code) {
        Instant now = Instant.now();
        Coupon coupon = coupons.findByCode(code)
                .orElseThrow(() -> new CouponNotFoundException(code));

        if (!coupon.isApplicableAt(now)) {
            throw new CouponNotApplicableException(code, reason(coupon, now));
        }

        try {
            redemptions.saveAndFlush(new Redemption(coupon.getId(), userId, now));
        } catch (DataIntegrityViolationException e) {
            throw new AlreadyRedeemedException(code);
        }

        if (coupons.incrementIfAvailable(coupon.getId()) == 0) {
            throw new CouponExhaustedException(code);
        }
        return new RedemptionResponse(code, coupon.getDiscountPercent(), now);
    }

    @Transactional
    public CouponResponse disable(String code) {
        Coupon coupon = coupons.findByCode(code)
                .orElseThrow(() -> new CouponNotFoundException(code));
        coupon.disable();
        return toResponse(coupon);
    }

    @Transactional(readOnly = true)
    public PageResponse<CouponResponse> list(Long cursor, int limit) {
        int safeLimit = Math.min(Math.max(limit, 1), 100);
        List<Coupon> rows = coupons.findByIdGreaterThanOrderByIdAsc(cursor == null ? 0L : cursor,
                org.springframework.data.domain.Limit.of(safeLimit + 1));
        boolean hasMore = rows.size() > safeLimit;
        List<Coupon> page = hasMore ? rows.subList(0, safeLimit) : rows;
        Long next = hasMore && !page.isEmpty() ? page.get(page.size() - 1).getId() : null;
        return new PageResponse<>(page.stream().map(this::toResponse).toList(), next, hasMore);
    }

    @Transactional(readOnly = true)
    public CouponResponse get(String code) {
        Coupon coupon = coupons.findByCode(code)
                .orElseThrow(() -> new CouponNotFoundException(code));
        return toResponse(coupon);
    }

    @Transactional
    public CouponResponse create(CouponRequest request) {
        Coupon coupon = new Coupon(request.code(), request.discountPercent(), request.maxUses(),
                Instant.now(), request.validUntil());
        Coupon saved = coupons.save(coupon);
        return new CouponResponse(saved.getCode(), saved.getDiscountPercent(), saved.getMaxUses(),
                saved.getUsedCount(), saved.getValidUntil(), saved.isActive());
    }

    private CouponResponse toResponse(Coupon coupon) {
        return new CouponResponse(coupon.getCode(), coupon.getDiscountPercent(), coupon.getMaxUses(),
                coupon.getUsedCount(), coupon.getValidUntil(), coupon.isActive());
    }

    private String reason(Coupon coupon, Instant now) {
        if (!coupon.isActive()) {
            return "disabled";
        }
        if (now.isBefore(coupon.getValidFrom())) {
            return "not started";
        }
        if (now.isAfter(coupon.getValidUntil())) {
            return "expired";
        }
        return "no uses left";
    }
}