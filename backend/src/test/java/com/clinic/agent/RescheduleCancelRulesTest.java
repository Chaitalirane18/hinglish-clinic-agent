package com.clinic.agent;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.clinic.agent.domain.AppUser;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;

class RescheduleCancelRulesTest extends AbstractIntegrationTest {
    @Autowired ObjectMapper om;
    final String auth() { return token(AppUser.Role.RECEPTIONIST); }

    private String create(Instant start) throws Exception {
        String body = mvc.perform(post("/api/appointments").header("Authorization", auth())
                        .contentType(MediaType.APPLICATION_JSON).content(bookingJson(patients().get(3).getId(), start)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return om.readTree(body).get("id").asText();
    }

    private void reschedule(String id, Instant to, int expected) throws Exception {
        mvc.perform(put("/api/appointments/" + id + "/reschedule").header("Authorization", auth())
                        .contentType(MediaType.APPLICATION_JSON).content("{\"startsAt\":\"" + to + "\"}"))
                .andExpect(status().is(expected));
    }

    @Test
    void cancelOnlyBooked_secondCancelIs422() throws Exception {
        String id = create(at(workday(8), "10:00"));
        mvc.perform(delete("/api/appointments/" + id).header("Authorization", auth()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("CANCELLED"));
        mvc.perform(delete("/api/appointments/" + id).header("Authorization", auth())).andExpect(status().isUnprocessableEntity());
    }

    @Test
    void cannotRescheduleCancelled() throws Exception {
        String id = create(at(workday(8), "10:30"));
        mvc.perform(delete("/api/appointments/" + id).header("Authorization", auth())).andExpect(status().isOk());
        reschedule(id, at(workday(8), "11:00"), 422);
    }

    @Test
    void rescheduleMovesAppointmentAndFreesOldSlot() throws Exception {
        String id = create(at(workday(9), "10:00"));
        reschedule(id, at(workday(9), "11:00"), 200);
        create(at(workday(9), "10:00")); // old slot is free again
    }

    @Test
    void rescheduleOntoTakenSlotIs409_andOutsideHoursIs422() throws Exception {
        String a = create(at(workday(10), "10:00"));
        create(at(workday(10), "10:30"));
        reschedule(a, at(workday(10), "10:30"), 409);
        reschedule(a, at(workday(10), "13:30"), 422);
    }

    @Test
    void unknownAppointmentIs404() throws Exception {
        mvc.perform(delete("/api/appointments/" + UUID.randomUUID()).header("Authorization", auth())).andExpect(status().isNotFound());
    }
}
