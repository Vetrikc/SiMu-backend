package org.example.booking.repository;

import org.example.booking.entity.Booking;
import org.example.booking.entity.BookingStatus;
import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;
import java.util.List;

public interface BookingRepository extends JpaRepository<Booking, Long> {

    @Query("""
            select b from Booking b
            where b.roomId = :roomId
              and b.status = :status
              and b.startsAt < :to
              and b.endsAt > :from
            order by b.startsAt
            """)
    List<Booking> findInRange(@Param("roomId") Long roomId,
                              @Param("from") Instant from,
                              @Param("to") Instant to,
                              @Param("status") BookingStatus status);

    @Query("""
            select b from Booking b
            where b.userId = :userId
              and (:cursorTime is null
                   or b.startsAt < :cursorTime
                   or (b.startsAt = :cursorTime and b.id < :cursorId))
            order by b.startsAt desc, b.id desc
            """)
    List<Booking> findMine(@Param("userId") Long userId,
                           @Param("cursorTime") Instant cursorTime,
                           @Param("cursorId") Long cursorId,
                           Limit limit);
}
