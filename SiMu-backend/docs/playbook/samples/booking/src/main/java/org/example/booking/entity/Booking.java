package org.example.booking.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.time.Instant;

@Entity
@Table(name = "bookings")
public class Booking {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "room_id", nullable = false)
    private Long roomId;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Column(name = "starts_at", nullable = false)
    private Instant startsAt;

    @Column(name = "ends_at", nullable = false)
    private Instant endsAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private BookingStatus status = BookingStatus.ACTIVE;

    @Column(name = "cancelled_at")
    private Instant cancelledAt;

    @Version
    private Long version;

    protected Booking() {
    }

    public Booking(Long roomId, Long userId, Instant startsAt, Instant endsAt) {
        this.roomId = roomId;
        this.userId = userId;
        this.startsAt = startsAt;
        this.endsAt = endsAt;
    }

    public void cancel(Long requesterId, Instant now) {
        if (!userId.equals(requesterId)) {
            throw new org.example.booking.exception.CancelNotAllowedException(
                    "only the owner can cancel booking " + id);
        }
        if (status != BookingStatus.ACTIVE) {
            throw new org.example.booking.exception.CancelNotAllowedException(
                    "booking " + id + " is not active");
        }
        if (!startsAt.isAfter(now)) {
            throw new org.example.booking.exception.CancelNotAllowedException(
                    "booking " + id + " has already started");
        }
        this.status = BookingStatus.CANCELLED;
        this.cancelledAt = now;
    }

    public Long getId() { return id; }
    public Long getRoomId() { return roomId; }
    public Long getUserId() { return userId; }
    public Instant getStartsAt() { return startsAt; }
    public Instant getEndsAt() { return endsAt; }
    public BookingStatus getStatus() { return status; }
}
