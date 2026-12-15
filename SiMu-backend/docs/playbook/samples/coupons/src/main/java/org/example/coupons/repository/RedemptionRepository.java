package org.example.coupons.repository;

import org.example.coupons.entity.Redemption;
import org.springframework.data.jpa.repository.JpaRepository;

public interface RedemptionRepository extends JpaRepository<Redemption, Long> {
}
