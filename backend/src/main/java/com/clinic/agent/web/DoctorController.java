package com.clinic.agent.web;

import com.clinic.agent.dto.Dtos.DoctorDto;
import com.clinic.agent.dto.Dtos.DoctorRequest;
import com.clinic.agent.dto.Dtos.SlotDto;
import com.clinic.agent.dto.Dtos.WorkingHoursDto;
import com.clinic.agent.service.AvailabilityService;
import com.clinic.agent.service.DoctorService;
import jakarta.validation.Valid;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
@RequiredArgsConstructor
public class DoctorController {
    private final DoctorService doctors;
    private final AvailabilityService availability;

    @GetMapping("/doctors")
    public List<DoctorDto> list() {
        return doctors.list();
    }

    @PostMapping("/doctors")
    @PreAuthorize("hasRole('ADMIN')")
    @ResponseStatus(HttpStatus.CREATED)
    public DoctorDto create(@Valid @RequestBody DoctorRequest r) {
        return doctors.create(r);
    }

    @PutMapping("/doctors/{id}")
    @PreAuthorize("hasRole('ADMIN')")
    public DoctorDto update(@PathVariable UUID id, @Valid @RequestBody DoctorRequest r) {
        return doctors.update(id, r);
    }

    @GetMapping("/doctors/{id}/working-hours")
    public List<WorkingHoursDto> hours(@PathVariable UUID id) {
        return doctors.workingHours(id);
    }

    @PutMapping("/doctors/{id}/working-hours")
    @PreAuthorize("hasRole('ADMIN')")
    public List<WorkingHoursDto> setHours(@PathVariable UUID id, @RequestBody List<@Valid WorkingHoursDto> rows) {
        return doctors.replaceWorkingHours(id, rows);
    }

    @GetMapping("/availability")
    public List<SlotDto> availability(@RequestParam UUID doctorId,
            @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date) {
        return availability.freeSlots(doctorId, date, null);
    }
}
