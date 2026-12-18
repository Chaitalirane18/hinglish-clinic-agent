package com.clinic.agent.service;

import com.clinic.agent.config.ClinicTime;
import com.clinic.agent.domain.Appointment;
import com.clinic.agent.domain.Appointment.Source;
import com.clinic.agent.domain.Appointment.Status;
import com.clinic.agent.domain.Doctor;
import com.clinic.agent.domain.WorkingHours;
import com.clinic.agent.dto.Dtos.AppointmentDto;
import com.clinic.agent.repo.AppointmentRepository;
import com.clinic.agent.repo.WorkingHoursRepository;
import com.clinic.agent.service.Errors.BusinessRuleException;
import com.clinic.agent.service.Errors.NotFoundException;
import com.clinic.agent.service.Errors.SlotConflictException;
import jakarta.persistence.criteria.Predicate;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.ConcurrencyFailureException;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class AppointmentService {
    static final String TAKEN = "That slot has just been taken. Please choose another time.";

    private final AppointmentRepository repo;
    private final WorkingHoursRepository hoursRepo;
    private final DoctorService doctors;
    private final PatientService patients;
    private final SlotHoldService holds;
    private final EventPublisher events;
    private final ClinicTime time;
    private final JdbcTemplate jdbc;

    @Transactional(readOnly = true)
    public List<AppointmentDto> list(LocalDate date, UUID doctorId, Status status) {
        return list(date, date, doctorId, status);
    }

    /** Appointments whose start falls on a clinic-local day in [from, to] (inclusive); null bounds are open. */
    @Transactional(readOnly = true)
    public List<AppointmentDto> list(LocalDate from, LocalDate to, UUID doctorId, Status status) {
        Specification<Appointment> spec = (root, q, cb) -> {
            List<Predicate> p = new ArrayList<>();
            if (from != null) p.add(cb.greaterThanOrEqualTo(root.get("startsAt"), time.toInstant(from, LocalTime.MIN)));
            if (to != null) p.add(cb.lessThan(root.get("startsAt"), time.toInstant(to.plusDays(1), LocalTime.MIN)));
            if (doctorId != null) p.add(cb.equal(root.get("doctor").get("id"), doctorId));
            if (status != null) p.add(cb.equal(root.get("status"), status));
            return cb.and(p.toArray(Predicate[]::new));
        };
        return repo.findAll(spec, org.springframework.data.domain.Sort.by("startsAt")).stream().map(AppointmentDto::of).toList();
    }

    @Transactional(readOnly = true)
    public Appointment get(UUID id) {
        return repo.findById(id).orElseThrow(() -> new NotFoundException("Appointment not found"));
    }

    @Transactional
    public AppointmentDto create(UUID doctorId, UUID patientId, Instant startsAt, String notes, Source source, String holder) {
        Doctor doctor = doctors.get(doctorId);
        if (!doctor.isActive()) throw new BusinessRuleException("This doctor is not available for booking");
        Instant ends = validateSlot(doctorId, startsAt);
        lockDoctor(doctorId);
        if (holds.heldByOther(doctorId, startsAt, holder)) throw new SlotConflictException(TAKEN);
        if (!repo.findBookedOverlapping(doctorId, startsAt, ends).isEmpty()) throw new SlotConflictException(TAKEN);

        Appointment a = new Appointment();
        a.setDoctor(doctor);
        a.setPatient(patients.get(patientId));
        a.setStartsAt(startsAt);
        a.setEndsAt(ends);
        a.setStatus(Status.BOOKED);
        a.setSource(source);
        a.setNotes(notes);
        a = save(a); // the exclusion constraint is the real guard against concurrent double bookings
        holds.release(doctorId, startsAt, holder);
        AppointmentDto dto = AppointmentDto.of(a);
        events.appointment("APPOINTMENT_CREATED", dto);
        return dto;
    }

    @Transactional
    public AppointmentDto reschedule(UUID id, Instant newStart, String holder) {
        Appointment a = get(id);
        requireBooked(a, "rescheduled");
        UUID doctorId = a.getDoctor().getId();
        Instant ends = validateSlot(doctorId, newStart);
        lockDoctor(doctorId);
        if (holds.heldByOther(doctorId, newStart, holder)) throw new SlotConflictException(TAKEN);
        if (repo.findBookedOverlapping(doctorId, newStart, ends).stream().anyMatch(o -> !o.getId().equals(id))) {
            throw new SlotConflictException(TAKEN);
        }
        a.setStartsAt(newStart);
        a.setEndsAt(ends);
        a = save(a);
        holds.release(doctorId, newStart, holder);
        AppointmentDto dto = AppointmentDto.of(a);
        events.appointment("APPOINTMENT_RESCHEDULED", dto);
        return dto;
    }

    @Transactional
    public AppointmentDto cancel(UUID id) {
        Appointment a = get(id);
        requireBooked(a, "cancelled");
        a.setStatus(Status.CANCELLED);
        AppointmentDto dto = AppointmentDto.of(repo.save(a));
        events.appointment("APPOINTMENT_CANCELLED", dto);
        return dto;
    }

    private static void requireBooked(Appointment a, String verb) {
        if (a.getStatus() != Status.BOOKED) {
            throw new BusinessRuleException("Only BOOKED appointments can be " + verb + " (this one is " + a.getStatus() + ")");
        }
    }

    /**
     * Serialises concurrent bookings for one doctor (transaction-scoped Postgres advisory lock). Without it, two
     * simultaneous inserts of the same slot can deadlock inside the exclusion-constraint check. The constraint
     * itself stays as the final, race-free guarantee.
     */
    private void lockDoctor(UUID doctorId) {
        jdbc.queryForObject("select pg_advisory_xact_lock(hashtext(?))::text", String.class, doctorId.toString());
    }

    private Appointment save(Appointment a) {
        try {
            return repo.saveAndFlush(a);
        } catch (DataIntegrityViolationException | ConcurrencyFailureException e) {
            throw new SlotConflictException(TAKEN, e);
        }
    }

    /** Rules: not in the past, inside a working-hours window of that doctor, aligned to the slot grid. Returns end instant. */
    Instant validateSlot(UUID doctorId, Instant start) {
        if (!start.isAfter(time.now())) throw new BusinessRuleException("Cannot book an appointment in the past");
        LocalDate date = time.localDate(start);
        LocalTime t = time.localTime(start);
        List<WorkingHours> windows = hoursRepo.findByDoctorIdAndDayOfWeekOrderByStartTime(doctorId, date.getDayOfWeek().getValue());
        if (windows.isEmpty()) throw new BusinessRuleException("The clinic is closed for this doctor on " + date.getDayOfWeek());
        for (WorkingHours w : windows) {
            LocalTime end = t.plusMinutes(w.getSlotMinutes());
            boolean inside = !t.isBefore(w.getStartTime()) && !end.isAfter(w.getEndTime()) && end.isAfter(t);
            if (inside) {
                long offset = ChronoUnit.MINUTES.between(w.getStartTime(), t);
                if (offset % w.getSlotMinutes() != 0 || t.getSecond() != 0) {
                    throw new BusinessRuleException("Appointments start every " + w.getSlotMinutes() + " minutes from " + w.getStartTime());
                }
                return start.plus(w.getSlotMinutes(), ChronoUnit.MINUTES);
            }
        }
        throw new BusinessRuleException("That time is outside the doctor's working hours");
    }
}
