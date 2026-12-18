package com.clinic.agent;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.clinic.agent.domain.AppUser;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

class SecurityTest extends AbstractIntegrationTest {
    private static final String DOCTOR = "{\"name\":\"Dr. Test\",\"specialization\":\"ENT\",\"consultationFee\":300}";

    @Test void apiRequiresToken() throws Exception { mvc.perform(get("/api/doctors")).andExpect(status().isUnauthorized()); }

    @Test
    void garbageTokenIs401() throws Exception {
        mvc.perform(get("/api/doctors").header("Authorization", "Bearer not.a.jwt")).andExpect(status().isUnauthorized());
    }

    @Test
    void loginWithSeededAdminReturnsWorkingToken() throws Exception {
        String body = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"admin@clinic.local\",\"password\":\"Admin@123\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.user.role").value("ADMIN")).andReturn().getResponse().getContentAsString();
        String token = new com.fasterxml.jackson.databind.ObjectMapper().readTree(body).get("token").asText();
        mvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.email").value("admin@clinic.local"));
    }

    @Test
    void wrongPasswordIs401() throws Exception {
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"admin@clinic.local\",\"password\":\"nope\"}"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void receptionistCannotCreateDoctor_adminCan() throws Exception {
        mvc.perform(post("/api/doctors").header("Authorization", token(AppUser.Role.RECEPTIONIST))
                .contentType(MediaType.APPLICATION_JSON).content(DOCTOR)).andExpect(status().isForbidden());
        mvc.perform(post("/api/doctors").header("Authorization", token(AppUser.Role.ADMIN))
                .contentType(MediaType.APPLICATION_JSON).content(DOCTOR)).andExpect(status().isCreated());
    }

    @Test
    void receptionistCannotListUsers() throws Exception {
        mvc.perform(get("/api/users").header("Authorization", token(AppUser.Role.RECEPTIONIST))).andExpect(status().isForbidden());
    }

    @Test
    void errorsAreProblemJson() throws Exception {
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON).content("{\"email\":\"bad\"}"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.title").value("Validation failed"));
    }

    @Test
    void healthAndPrometheusArePublic() throws Exception {
        mvc.perform(get("/actuator/prometheus")).andExpect(status().isOk());
    }
}
