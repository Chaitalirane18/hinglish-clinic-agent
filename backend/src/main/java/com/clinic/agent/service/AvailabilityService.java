package com.clinic.agent.service;

import com.clinic.agent.config.ClinicTime;
import com.clinic.agent.domain.Appointment;
import com.clinic.agent.domain.Doctor;
import com.clinic.agent.domain.WorkingHours;
import com.clinic.agent.dto.Dtos.SlotDto;
import com.clinic.agent.repo.AppointmentRepository;
import com.clinic.agent.repo.WorkingHoursRepository;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class AvailabilityService {
    private final DoctorService doctors;
    private final WorkingHoursRepository hoursRepo;
    private final AppointmentRepository appointments;
    private final SlotHoldService holds;
    private final ClinicTime time;

    /** Free slots for a doctor on a (clinic-local) date. Past slots, booked slots and slots held by others are removed. */
    @Transactional(readOnly = true)
    public List<SlotDto> freeSlots(UUID doctorId, LocalDate date, String holder) {
        Doctor d = doctors.get(doctorId);
        if (!d.isActive()) return List.of();
        List<WorkingHours> windows = hoursRepo.findByDoctorIdAndDayOfWeekOrderByStartTime(doctorId, date.getDayOfWeek().getValue());
        Instant dayStart = time.toInstant(date, LocalTime.MIN);
        Instant dayEnd = time.toInstant(date.plusDays(1), LocalTime.MIN);
        List<Appointment> booked = appointments.findBookedOverlapping(doctorId, dayStart, dayEnd);
        Instant now = time.now();

        List<SlotDto> out = new ArrayList<>();
        for (WorkingHours w : windows) {
            for (LocalTime t = w.getStartTime();
                    !t.plusMinutes(w.getSlotMinutes()).isAfter(w.getEndTime()) && t.isBefore(t.plusMinutes(w.getSlotMinutes()));
                    t = t.plusMinutes(w.getSlotMinutes())) {
                Instant s = time.toInstant(date, t);
                Instant e = s.plusSeconds(w.getSlotMinutes() * 60L);
                boolean taken = booked.stream().anyMatch(a -> a.getStartsAt().isBefore(e) && a.getEndsAt().isAfter(s));
                if (s.isAfter(now) && !taken && !holds.heldByOther(doctorId, s, holder)) {
                    out.add(new SlotDto(s, t.toString(), t.plusMinutes(w.getSlotMinutes()).toString()));
                }
            }
        }
        return out;
    }
}
