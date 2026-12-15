package org.example.booking.service;

import org.example.booking.dto.BookingRequest;
import org.example.booking.dto.BookingResponse;
import org.example.booking.dto.PageResponse;
import org.example.booking.entity.Booking;
import org.example.booking.entity.BookingStatus;
import org.example.booking.exception.BookingNotFoundException;
import org.example.booking.exception.SlotTakenException;
import org.example.booking.repository.BookingRepository;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Limit;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.List;

@Service
public class BookingService {

    private static final String EXCLUSION_SQLSTATE = "23P01";

    private final BookingRepository repository;

    public BookingService(BookingRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public BookingResponse create(Long userId, BookingRequest request) {
        Booking booking = new Booking(request.roomId(), userId, request.startsAt(), request.endsAt());
        try {
            return toResponse(repository.saveAndFlush(booking));
        } catch (DataIntegrityViolationException e) {
            if (isExclusionViolation(e)) {
                throw new SlotTakenException(request.roomId(), request.startsAt(), request.endsAt());
            }
            throw e;
        }
    }

    @Transactional
    public void cancel(Long userId, Long bookingId) {
        Booking booking = repository.findById(bookingId)
                .orElseThrow(() -> new BookingNotFoundException(bookingId));
        booking.cancel(userId, Instant.now());
    }

    @Transactional(readOnly = true)
    public PageResponse<BookingResponse> mine(Long userId, String cursor, int limit) {
        Instant cursorTime = null;
        Long cursorId = null;
        if (cursor != null && !cursor.isBlank()) {
            String[] parts = cursor.split("_", 2);
            cursorTime = Instant.ofEpochMilli(Long.parseLong(parts[0]));
            cursorId = Long.parseLong(parts[1]);
        }

        List<Booking> rows = repository.findMine(userId, cursorTime, cursorId, Limit.of(limit + 1));
        boolean hasMore = rows.size() > limit;
        List<Booking> page = hasMore ? rows.subList(0, limit) : rows;

        String next = null;
        if (hasMore && !page.isEmpty()) {
            Booking last = page.get(page.size() - 1);
            next = last.getStartsAt().toEpochMilli() + "_" + last.getId();
        }
        return new PageResponse<>(page.stream().map(this::toResponse).toList(), next, hasMore);
    }

    private boolean isExclusionViolation(DataIntegrityViolationException e) {
        Throwable cause = e.getMostSpecificCause();
        return cause instanceof java.sql.SQLException sql
                && EXCLUSION_SQLSTATE.equals(sql.getSQLState());
    }

    private BookingResponse toResponse(Booking booking) {
        return new BookingResponse(booking.getId(), booking.getRoomId(), booking.getStartsAt(),
                booking.getEndsAt(), booking.getStatus());
    }
}