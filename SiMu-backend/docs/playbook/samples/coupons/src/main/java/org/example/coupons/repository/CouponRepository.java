package org.example.coupons.repository;

import org.example.coupons.entity.Coupon;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import org.springframework.data.domain.Limit;

import java.util.List;
import java.util.Optional;

public interface CouponRepository extends JpaRepository<Coupon, Long> {

    Optional<Coupon> findByCode(String code);

    List<Coupon> findByIdGreaterThanOrderByIdAsc(Long cursor, Limit limit);

    /**
     * Атомарно увеличивает счётчик, только если лимит не достигнут.
     * 0 строк = лимит исчерпан (гонка уже проиграна другим запросом).
     */
    @Modifying(clearAutomatically = true)
    @Query("update Coupon c set c.usedCount = c.usedCount + 1 "
            + "where c.id = :id and c.usedCount < c.maxUses and c.active = true")
    int incrementIfAvailable(@Param("id") Long id);
}