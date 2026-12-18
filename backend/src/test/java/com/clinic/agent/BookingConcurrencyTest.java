package com.clinic.agent;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;

class BookingConcurrencyTest extends AbstractIntegrationTest {
    @Autowired JdbcTemplate jdbc;

    @Test
    void twoConcurrentBookingsOfSameSlot_oneSucceeds_oneGets409() throws Exception {
        Instant start = at(workday(3), "10:00");
        UUID p1 = patients().get(0).getId();
        UUID p2 = patients().get(1).getId();
        String auth = token(com.clinic.agent.domain.AppUser.Role.RECEPTIONIST);

        CountDownLatch go = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Future<Integer>> results = new ArrayList<>();
        for (UUID p : List.of(p1, p2)) {
            results.add(pool.submit(() -> {
                go.await();
                return mvc.perform(post("/api/appointments").header("Authorization", auth)
                                .contentType(MediaType.APPLICATION_JSON).content(bookingJson(p, start)))
                        .andReturn().getResponse().getStatus();
            }));
        }
        go.countDown();
        List<Integer> statuses = new ArrayList<>();
        for (Future<Integer> f : results) statuses.add(f.get());
        pool.shutdown();

        Collections.sort(statuses);
        assertThat(statuses).containsExactly(201, 409);
    }

    @Test
    void databaseConstraintRejectsOverlap_evenWithoutTheServiceLayer() {
        Instant start = at(workday(4), "11:00");
        String sql = """
                insert into appointments (doctor_id, patient_id, starts_at, ends_at, status, source)
                values (?, ?, ?, ?, 'BOOKED', 'MANUAL')""";
        UUID patient = patients().get(0).getId();
        java.sql.Timestamp s = java.sql.Timestamp.from(start);
        jdbc.update(sql, DR_SHARMA, patient, s, java.sql.Timestamp.from(start.plusSeconds(1800)));
        // overlapping (starts 15 min later) must be rejected by the EXCLUDE constraint
        assertThatThrownBy(() -> jdbc.update(sql, DR_SHARMA, patient,
                java.sql.Timestamp.from(start.plusSeconds(900)), java.sql.Timestamp.from(start.plusSeconds(2700))))
                .isInstanceOf(DataIntegrityViolationException.class);
        // a CANCELLED row on the same slot is allowed (constraint only covers BOOKED)
        jdbc.update("""
                insert into appointments (doctor_id, patient_id, starts_at, ends_at, status, source)
                values (?, ?, ?, ?, 'CANCELLED', 'MANUAL')""", DR_SHARMA, patient, s,
                java.sql.Timestamp.from(start.plusSeconds(1800)));
    }
}
