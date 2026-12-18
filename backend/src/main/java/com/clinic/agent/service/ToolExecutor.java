package com.clinic.agent.service;

import com.clinic.agent.config.ClinicTime;
import com.clinic.agent.domain.Appointment;
import com.clinic.agent.domain.Doctor;
import com.clinic.agent.domain.Patient;
import com.clinic.agent.dto.Dtos.AppointmentDto;
import com.clinic.agent.dto.Dtos.SlotDto;
import com.clinic.agent.repo.AppointmentRepository;
import com.clinic.agent.repo.PatientRepository;
import com.clinic.agent.service.Errors.BusinessRuleException;
import com.clinic.agent.service.Errors.NotFoundException;
import com.clinic.agent.service.Errors.SlotConflictException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

/** Maps the agent's tool names to the real services and returns structured JSON-friendly results. */
@Service
@RequiredArgsConstructor
@Slf4j
public class ToolExecutor {
    public static final List<String> TOOL_NAMES = List.of(
            "check_availability", "book_appointment", "reschedule_appointment", "cancel_appointment", "get_clinic_info");

    private final DoctorService doctors;
    private final PatientService patients;
    private final PatientRepository patientRepo;
    private final AppointmentRepository appointmentRepo;
    private final AppointmentService appointments;
    private final AvailabilityService availability;
    private final SlotHoldService holds;
    private final ClinicInfoService clinicInfo;
    private final ClinicTime time;

    /** Never throws: business errors become {ok:false, error:"..."} so the LLM can explain them to the caller. */
    public Map<String, Object> execute(String tool, Map<String, Object> args, UUID sessionId) {
        Map<String, Object> a = args == null ? Map.of() : args;
        String holder = sessionId == null ? null : sessionId.toString();
        try {
            return switch (tool) {
                case "check_availability" -> checkAvailability(a, holder);
                case "book_appointment" -> book(a, holder);
                case "reschedule_appointment" -> reschedule(a, holder);
                case "cancel_appointment" -> cancel(a);
                case "get_clinic_info" -> ok(clinicInfo.get(str(a, "topic")));
                default -> error("Unknown tool '" + tool + "'");
            };
        } catch (SlotConflictException | BusinessRuleException | NotFoundException e) {
            return error(e.getMessage());
        } catch (RuntimeException e) {
            log.error("Tool {} failed", tool, e);
            return error("Internal error while running " + tool);
        }
    }

    private Map<String, Object> checkAvailability(Map<String, Object> a, String holder) {
        Doctor d = doctors.resolveByName(str(a, "doctor"));
        LocalDate date = date(str(a, "date"));
        List<SlotDto> free = availability.freeSlots(d.getId(), date, holder);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("doctor", d.getName());
        r.put("date", date.toString());
        r.put("free_slots", free.stream().map(SlotDto::start).limit(16).toList());
        r.put("total_free", free.size());
        String t = str(a, "time");
        if (!t.isBlank()) { // the agent is proposing a specific slot: hold it for the caller
            LocalTime lt = time(t);
            Instant start = time.toInstant(date, lt);
            boolean isFree = free.stream().anyMatch(s -> s.startsAt().equals(start));
            boolean held = isFree && holds.tryHold(d.getId(), start, holder);
            r.put("requested_time", lt.toString());
            r.put("requested_slot_free", held);
            if (held) r.put("held_for_seconds", holds.ttlSeconds());
        }
        return ok(r);
    }

    private Map<String, Object> book(Map<String, Object> a, String holder) {
        Doctor d = doctors.resolveByName(str(a, "doctor"));
        Patient p = patients.findOrCreate(str(a, "patient_name"), str(a, "phone"));
        Instant start = time.toInstant(date(str(a, "date")), time(str(a, "time")));
        AppointmentDto dto = appointments.create(d.getId(), p.getId(), start, null, Appointment.Source.VOICE, holder);
        return ok(summary(dto));
    }

    private Map<String, Object> reschedule(Map<String, Object> a, String holder) {
        Appointment ap = resolveAppointment(str(a, "appointment_id"));
        Instant start = time.toInstant(date(str(a, "new_date")), time(str(a, "new_time")));
        return ok(summary(appointments.reschedule(ap.getId(), start, holder)));
    }

    private Map<String, Object> cancel(Map<String, Object> a) {
        Appointment ap = resolveAppointment(str(a, "appointment_id"));
        return ok(summary(appointments.cancel(ap.getId())));
    }

    /** Accepts an appointment UUID, or the caller's phone number (resolves to their single upcoming appointment). */
    Appointment resolveAppointment(String ref) {
        try {
            return appointments.get(UUID.fromString(ref.trim()));
        } catch (IllegalArgumentException notUuid) {
            String phone = PatientService.normalisePhone(ref);
            List<Appointment> upcoming = patientRepo.findByPhone(phone).stream()
                    .flatMap(p -> appointmentRepo.findUpcomingForPatient(p.getId(), time.now()).stream())
                    .sorted(java.util.Comparator.comparing(Appointment::getStartsAt)).toList();
            if (upcoming.isEmpty()) throw new NotFoundException("No upcoming booked appointment found for that phone number");
            if (upcoming.size() > 1) {
                String opts = String.join("; ", upcoming.stream().map(x -> x.getId() + " = " + x.getDoctor().getName()
                        + " on " + time.localDate(x.getStartsAt()) + " " + time.localTime(x.getStartsAt())).toList());
                throw new BusinessRuleException("Several upcoming appointments, ask which one (use its id): " + opts);
            }
            return upcoming.get(0);
        }
    }

    private Map<String, Object> summary(AppointmentDto d) {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("appointment_id", d.id());
        r.put("doctor", d.doctorName());
        r.put("patient", d.patientName());
        r.put("date", time.localDate(d.startsAt()).toString());
        r.put("time", time.localTime(d.startsAt()).toString());
        r.put("status", d.status());
        return r;
    }

    private static Map<String, Object> ok(Map<String, Object> data) {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("ok", true);
        r.putAll(data);
        return r;
    }

    private static Map<String, Object> error(String msg) {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("ok", false);
        r.put("error", msg);
        return r;
    }

    private static String str(Map<String, Object> a, String k) {
        Object v = a.get(k);
        return v == null ? "" : v.toString().trim();
    }

    private static LocalDate date(String s) {
        try {
            return LocalDate.parse(s);
        } catch (DateTimeParseException e) {
            throw new BusinessRuleException("Date must be in YYYY-MM-DD format, got '" + s + "'");
        }
    }

    private static LocalTime time(String s) {
        try {
            return LocalTime.parse(s);
        } catch (DateTimeParseException e) {
            throw new BusinessRuleException("Time must be in 24h HH:mm format, got '" + s + "'");
        }
    }
}
