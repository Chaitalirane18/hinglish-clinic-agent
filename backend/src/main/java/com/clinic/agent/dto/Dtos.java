package com.clinic.agent.dto;

import com.clinic.agent.domain.Appointment;
import com.clinic.agent.domain.AppUser;
import com.clinic.agent.domain.CallEvent;
import com.clinic.agent.domain.CallSession;
import com.clinic.agent.domain.Doctor;
import com.clinic.agent.domain.Patient;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** All request/response DTOs. Records only; entities never leave the service layer. */
public final class Dtos {
    private Dtos() {}

    // ---- auth / users
    public record LoginRequest(@NotBlank @Email String email, @NotBlank String password) {}

    public record UserDto(UUID id, String email, String fullName, AppUser.Role role) {
        public static UserDto of(AppUser u) {
            return new UserDto(u.getId(), u.getEmail(), u.getFullName(), u.getRole());
        }
    }

    public record LoginResponse(String token, long expiresInSeconds, UserDto user) {}

    public record CreateUserRequest(
            @NotBlank @Email String email,
            @NotBlank @Size(min = 8) String password,
            @NotBlank String fullName,
            @NotNull AppUser.Role role) {}

    // ---- doctors
    public record DoctorDto(UUID id, String name, String specialization, BigDecimal consultationFee, boolean active) {
        public static DoctorDto of(Doctor d) {
            return new DoctorDto(d.getId(), d.getName(), d.getSpecialization(), d.getConsultationFee(), d.isActive());
        }
    }

    public record DoctorRequest(
            @NotBlank String name,
            @NotBlank String specialization,
            @NotNull @PositiveOrZero BigDecimal consultationFee,
            Boolean active) {}

    public record WorkingHoursDto(
            @Min(1) @Max(7) int dayOfWeek,
            @NotNull @Schema(type = "string", format = "time", example = "10:00") LocalTime startTime,
            @NotNull @Schema(type = "string", format = "time", example = "13:00") LocalTime endTime,
            @Min(5) int slotMinutes) {}

    // ---- patients
    public record PatientDto(UUID id, String name, String phone, String languagePref) {
        public static PatientDto of(Patient p) {
            return new PatientDto(p.getId(), p.getName(), p.getPhone(), p.getLanguagePref());
        }
    }

    public record PatientRequest(@NotBlank String name, @NotBlank String phone, String languagePref) {}

    // ---- availability / appointments
    public record SlotDto(Instant startsAt, String start, String end) {}

    public record AppointmentDto(
            UUID id,
            UUID doctorId,
            String doctorName,
            UUID patientId,
            String patientName,
            String patientPhone,
            Instant startsAt,
            Instant endsAt,
            Appointment.Status status,
            Appointment.Source source,
            String notes) {
        public static AppointmentDto of(Appointment a) {
            return new AppointmentDto(
                    a.getId(), a.getDoctor().getId(), a.getDoctor().getName(), a.getPatient().getId(),
                    a.getPatient().getName(), a.getPatient().getPhone(), a.getStartsAt(), a.getEndsAt(),
                    a.getStatus(), a.getSource(), a.getNotes());
        }
    }

    public record CreateAppointmentRequest(
            @NotNull UUID doctorId, @NotNull UUID patientId, @NotNull Instant startsAt, String notes) {}

    public record RescheduleRequest(@NotNull Instant startsAt) {}

    // ---- voice
    public record VoiceSessionDto(
            UUID id, Instant startedAt, Instant endedAt, CallSession.Outcome outcome, UUID patientId,
            Long durationSeconds) {
        public static VoiceSessionDto of(CallSession s) {
            Long dur = s.getEndedAt() == null ? null : s.getEndedAt().getEpochSecond() - s.getStartedAt().getEpochSecond();
            return new VoiceSessionDto(
                    s.getId(), s.getStartedAt(), s.getEndedAt(), s.getOutcome(),
                    s.getPatient() == null ? null : s.getPatient().getId(), dur);
        }
    }

    public record CallEventDto(
            UUID id, int seq, CallEvent.Kind kind, Map<String, Object> payload, Integer sttMs, Integer llmMs,
            Integer ttsMs, Instant createdAt) {
        public static CallEventDto of(CallEvent e) {
            return new CallEventDto(
                    e.getId(), e.getSeq(), e.getKind(), e.getPayload(), e.getSttMs(), e.getLlmMs(), e.getTtsMs(),
                    e.getCreatedAt());
        }
    }

    public record VoiceSessionDetail(VoiceSessionDto session, List<CallEventDto> events) {}

    public record StartSessionResponse(UUID sessionId, Instant startedAt, String greeting) {}

    public record ActionDto(String tool, Map<String, Object> arguments, Map<String, Object> result, boolean ok) {}

    public record Timings(long sttMs, long llmMs, long ttsMs, long totalMs) {}

    public record TurnResponse(
            String transcript,
            String replyText,
            String replyAudioBase64,
            List<ActionDto> actions,
            CallSession.Outcome sessionOutcome,
            Timings timings) {}

    // ---- analytics
    public record StageLatency(double p50, double p95) {}

    public record DayCount(String date, long count) {}

    public record AnalyticsSummary(
            long callsToday,
            double bookingSuccessRate,
            double avgLatencyMs,
            double p95LatencyMs,
            double noShowRate,
            List<DayCount> callsPerDay,
            Map<String, StageLatency> stageLatency) {}

    // ---- AI service wire format (snake_case)
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record ToolCall(String id, String name, Map<String, Object> arguments) {}

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record HistoryMessage(
            String role,
            String content,
            @JsonProperty("tool_calls") List<ToolCall> toolCalls,
            @JsonProperty("tool_call_id") String toolCallId,
            String name) {}

    public record AgentRequest(
            List<HistoryMessage> history,
            @JsonProperty("user_text") String userText,
            @JsonProperty("today_iso") String todayIso,
            List<String> tools) {}

    public record AgentResponse(
            @JsonProperty("reply_text") String replyText,
            @JsonProperty("tool_calls") List<ToolCall> toolCalls) {}

    public record SttResponse(String text, String language, @JsonProperty("duration_ms") Long durationMs) {}

    public record TtsRequest(String text) {}

    public record TtsResponse(@JsonProperty("audio_base64") String audioBase64, String mime) {}
}
