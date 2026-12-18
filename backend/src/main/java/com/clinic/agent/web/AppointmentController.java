package com.clinic.agent.web;

import com.clinic.agent.domain.Appointment.Source;
import com.clinic.agent.domain.Appointment.Status;
import com.clinic.agent.dto.Dtos.AppointmentDto;
import com.clinic.agent.dto.Dtos.CreateAppointmentRequest;
import com.clinic.agent.dto.Dtos.RescheduleRequest;
import com.clinic.agent.service.AppointmentService;
import jakarta.validation.Valid;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/appointments")
@RequiredArgsConstructor
public class AppointmentController {
    private final AppointmentService appointments;

    @GetMapping
    public List<AppointmentDto> list(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to,
            @RequestParam(required = false) UUID doctorId,
            @RequestParam(required = false) Status status) {
        if (date != null) return appointments.list(date, doctorId, status);
        return appointments.list(from, to, doctorId, status);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public AppointmentDto create(@Valid @RequestBody CreateAppointmentRequest r) {
        return appointments.create(r.doctorId(), r.patientId(), r.startsAt(), r.notes(), Source.MANUAL, null);
    }

    @PutMapping("/{id}/reschedule")
    public AppointmentDto reschedule(@PathVariable UUID id, @Valid @RequestBody RescheduleRequest r) {
        return appointments.reschedule(id, r.startsAt(), null);
    }

    @DeleteMapping("/{id}")
    public AppointmentDto cancel(@PathVariable UUID id) {
        return appointments.cancel(id);
    }
}
