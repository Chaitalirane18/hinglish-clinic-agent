package com.clinic.agent;

import com.clinic.agent.domain.AppUser;
import com.clinic.agent.domain.Patient;
import com.clinic.agent.repo.PatientRepository;
import com.clinic.agent.security.JwtService;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

/** One shared Postgres 16 container for all integration tests (Flyway runs the real migrations). */
@SpringBootTest
@AutoConfigureMockMvc
@org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability
public abstract class AbstractIntegrationTest {
    static final PostgreSQLContainer<?> PG = new PostgreSQLContainer<>("postgres:16-alpine");
    static final ZoneId IST = ZoneId.of("Asia/Kolkata");
    static final UUID DR_SHARMA = UUID.fromString("11111111-1111-1111-1111-111111111111");

    static {
        PG.start();
    }

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", PG::getJdbcUrl);
        r.add("spring.datasource.username", PG::getUsername);
        r.add("spring.datasource.password", PG::getPassword);
        r.add("spring.data.redis.port", () -> "1"); // no Redis in tests: slot holds fail open
        r.add("management.health.redis.enabled", () -> "false");
    }

    @Autowired protected MockMvc mvc;
    @Autowired protected JwtService jwt;
    @Autowired protected PatientRepository patientRepo;

    protected String token(AppUser.Role role) {
        AppUser u = new AppUser();
        u.setEmail(role.name().toLowerCase() + "@test.local");
        u.setRole(role);
        return "Bearer " + jwt.issue(u);
    }

    protected List<Patient> patients() {
        return patientRepo.findAll();
    }

    /** The n-th working day (Mon-Sat) from tomorrow, so tests never touch the past or Sundays. */
    protected static LocalDate workday(int n) {
        LocalDate d = LocalDate.now(IST);
        int found = 0;
        while (found < n) {
            d = d.plusDays(1);
            if (d.getDayOfWeek() != DayOfWeek.SUNDAY) found++;
        }
        return d;
    }

    protected static LocalDate nextSunday() {
        LocalDate d = LocalDate.now(IST).plusDays(1);
        while (d.getDayOfWeek() != DayOfWeek.SUNDAY) d = d.plusDays(1);
        return d;
    }

    protected static Instant at(LocalDate d, String hhmm) {
        return d.atTime(LocalTime.parse(hhmm)).atZone(IST).toInstant();
    }

    protected String bookingJson(UUID patientId, Instant start) {
        return "{\"doctorId\":\"%s\",\"patientId\":\"%s\",\"startsAt\":\"%s\"}".formatted(DR_SHARMA, patientId, start);
    }
}
