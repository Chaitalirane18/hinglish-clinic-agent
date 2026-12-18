package com.clinic.agent;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.clinic.agent.domain.AppUser;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

class WorkingHoursValidationTest extends AbstractIntegrationTest {
    private void book(Instant start, int expectedStatus) throws Exception {
        UUID p = patients().get(2).getId();
        mvc.perform(post("/api/appointments").header("Authorization", token(AppUser.Role.RECEPTIONIST))
                        .contentType(MediaType.APPLICATION_JSON).content(bookingJson(p, start)))
                .andExpect(status().is(expectedStatus));
    }

    @Test void rejectsPast() throws Exception { book(at(LocalDate.now(IST).minusDays(1), "10:00"), 422); }

    @Test void rejectsClosedSunday() throws Exception { book(at(nextSunday(), "10:00"), 422); }

    @Test void rejectsBeforeOpening() throws Exception { book(at(workday(5), "09:00"), 422); }

    @Test void rejectsLunchGap() throws Exception { book(at(workday(5), "13:00"), 422); }

    @Test void rejectsAfterClosing() throws Exception { book(at(workday(5), "18:00"), 422); }

    @Test void rejectsSlotCrossingClosing() throws Exception { book(at(workday(5), "17:45"), 422); }

    @Test void acceptsLastSlotOfDay() throws Exception { book(at(workday(5), "17:30"), 201); }

    @Test void acceptsFirstSlotAfterLunch() throws Exception { book(at(workday(5), "14:00"), 201); }

    @Test
    void availabilityExcludesBookedLunchAndSunday() throws Exception {
        LocalDate d = workday(6);
        book(at(d, "10:00"), 201);
        String auth = token(AppUser.Role.RECEPTIONIST);
        mvc.perform(get("/api/availability").header("Authorization", auth).param("doctorId", DR_SHARMA.toString()).param("date", d.toString()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[?(@.start=='10:00')]").isEmpty())
                .andExpect(jsonPath("$[?(@.start=='10:30')]").isNotEmpty())
                .andExpect(jsonPath("$[?(@.start=='13:00')]").isEmpty());
        mvc.perform(get("/api/availability").header("Authorization", auth).param("doctorId", DR_SHARMA.toString()).param("date", nextSunday().toString()))
                .andExpect(status().isOk()).andExpect(jsonPath("$").isEmpty());
    }
}
