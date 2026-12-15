package org.example.booking.controller;

import jakarta.validation.Valid;
import org.example.booking.dto.BookingRequest;
import org.example.booking.dto.BookingResponse;
import org.example.booking.dto.PageResponse;
import org.example.booking.service.BookingService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.net.URI;

@RestController
@RequestMapping("/api/v1")
public class BookingController {

    private final BookingService service;

    public BookingController(BookingService service) {
        this.service = service;
    }

    @PostMapping("/bookings")
    @PreAuthorize("hasRole('USER')")
    public ResponseEntity<BookingResponse> create(
            @RequestAttribute(value = "simu.userId", required = false) Long userId,
            @Valid @RequestBody BookingRequest request) {
        Long currentUser = requireUser(userId);
        BookingResponse body = service.create(currentUser, request);
        return ResponseEntity.created(URI.create("/api/v1/bookings/" + body.id())).body(body);
    }

    @DeleteMapping("/bookings/{id}")
    @PreAuthorize("hasRole('USER')")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void cancel(@RequestAttribute(value = "simu.userId", required = false) Long userId,
                       @PathVariable Long id) {
        service.cancel(requireUser(userId), id);
    }

    @GetMapping("/me/bookings")
    public PageResponse<BookingResponse> mine(
            @RequestAttribute(value = "simu.userId", required = false) Long userId,
            @RequestParam(required = false) String cursor,
            @RequestParam(defaultValue = "20") int limit) {
        int safeLimit = Math.min(Math.max(limit, 1), 100);
        return service.mine(requireUser(userId), cursor, safeLimit);
    }

    private Long requireUser(Long userId) {
        if (userId == null) {
            throw new IllegalStateException("userId attribute is missing: check the auth filter");
        }
        return userId;
    }
}
