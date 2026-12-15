package org.example.coupons.controller;

import jakarta.validation.Valid;
import org.example.coupons.dto.CouponRequest;
import org.example.coupons.dto.CouponResponse;
import org.example.coupons.dto.PageResponse;
import org.example.coupons.dto.RedemptionResponse;
import org.example.coupons.service.CouponService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.net.URI;

@RestController
@RequestMapping("/api/v1/coupons")
public class CouponController {

    private final CouponService service;

    public CouponController(CouponService service) {
        this.service = service;
    }

    @PostMapping("/{code}/redeem")
    @PreAuthorize("hasRole('USER')")
    public RedemptionResponse redeem(
            @RequestAttribute(value = "simu.userId", required = false) Long userId,
            @PathVariable String code) {
        if (userId == null) {
            throw new org.example.coupons.exception.CouponNotApplicableException(code, "user is not authenticated");
        }
        return service.redeem(userId, code);
    }

    @GetMapping("/{code}")
    public CouponResponse get(@PathVariable String code) {
        return service.get(code);
    }

    @GetMapping
    public PageResponse<CouponResponse> list(@RequestParam(required = false) Long cursor,
                                             @RequestParam(defaultValue = "20") int limit) {
        return service.list(cursor, limit);
    }

    @PatchMapping("/{code}/disable")
    @PreAuthorize("hasRole('ADMIN')")
    public CouponResponse disable(@PathVariable String code) {
        return service.disable(code);
    }

    @PostMapping
    @PreAuthorize("hasRole('ADMIN')")
    public ResponseEntity<CouponResponse> create(@Valid @RequestBody CouponRequest request) {
        CouponResponse body = service.create(request);
        return ResponseEntity.created(URI.create("/api/v1/coupons/" + body.code())).body(body);
    }
}