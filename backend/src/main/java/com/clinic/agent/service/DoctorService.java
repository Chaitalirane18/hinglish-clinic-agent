package com.clinic.agent.service;

import com.clinic.agent.domain.Doctor;
import com.clinic.agent.domain.WorkingHours;
import com.clinic.agent.dto.Dtos.DoctorDto;
import com.clinic.agent.dto.Dtos.DoctorRequest;
import com.clinic.agent.dto.Dtos.WorkingHoursDto;
import com.clinic.agent.repo.DoctorRepository;
import com.clinic.agent.repo.WorkingHoursRepository;
import com.clinic.agent.service.Errors.BusinessRuleException;
import com.clinic.agent.service.Errors.NotFoundException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class DoctorService {
    private final DoctorRepository repo;
    private final WorkingHoursRepository hoursRepo;

    @Transactional(readOnly = true)
    public List<DoctorDto> list() {
        return repo.findAll().stream().sorted(Comparator.comparing(Doctor::getName)).map(DoctorDto::of).toList();
    }

    @Transactional(readOnly = true)
    public Doctor get(UUID id) {
        return repo.findById(id).orElseThrow(() -> new NotFoundException("Doctor not found"));
    }

    @Transactional
    public DoctorDto create(DoctorRequest r) {
        Doctor d = new Doctor();
        apply(d, r);
        return DoctorDto.of(repo.save(d));
    }

    @Transactional
    public DoctorDto update(UUID id, DoctorRequest r) {
        Doctor d = get(id);
        apply(d, r);
        return DoctorDto.of(repo.save(d));
    }

    private static void apply(Doctor d, DoctorRequest r) {
        d.setName(r.name().trim());
        d.setSpecialization(r.specialization().trim());
        d.setConsultationFee(r.consultationFee());
        if (r.active() != null) d.setActive(r.active());
    }

    @Transactional(readOnly = true)
    public List<WorkingHoursDto> workingHours(UUID doctorId) {
        get(doctorId);
        return hoursRepo.findByDoctorIdOrderByDayOfWeekAscStartTimeAsc(doctorId).stream()
                .map(w -> new WorkingHoursDto(w.getDayOfWeek(), w.getStartTime(), w.getEndTime(), w.getSlotMinutes()))
                .toList();
    }

    /** Replaces the whole weekly schedule. Windows on the same day must not overlap. */
    @Transactional
    public List<WorkingHoursDto> replaceWorkingHours(UUID doctorId, List<WorkingHoursDto> rows) {
        Doctor d = get(doctorId);
        List<WorkingHoursDto> sorted = rows.stream()
                .sorted(Comparator.comparingInt(WorkingHoursDto::dayOfWeek).thenComparing(WorkingHoursDto::startTime))
                .toList();
        for (int i = 0; i < sorted.size(); i++) {
            WorkingHoursDto w = sorted.get(i);
            if (!w.startTime().isBefore(w.endTime())) throw new BusinessRuleException("Start time must be before end time");
            if (i > 0 && sorted.get(i - 1).dayOfWeek() == w.dayOfWeek()
                    && sorted.get(i - 1).endTime().isAfter(w.startTime())) {
                throw new BusinessRuleException("Working-hour windows overlap on day " + w.dayOfWeek());
            }
        }
        hoursRepo.deleteByDoctorId(doctorId);
        hoursRepo.flush();
        List<WorkingHours> entities = new ArrayList<>();
        for (WorkingHoursDto w : sorted) {
            WorkingHours e = new WorkingHours();
            e.setDoctor(d);
            e.setDayOfWeek(w.dayOfWeek());
            e.setStartTime(w.startTime());
            e.setEndTime(w.endTime());
            e.setSlotMinutes(w.slotMinutes());
            entities.add(e);
        }
        hoursRepo.saveAll(entities);
        return sorted;
    }

    /** Fuzzy name/specialization lookup for voice tool calls ("doctor sharma", "skin doctor", "physician"). */
    @Transactional(readOnly = true)
    public Doctor resolveByName(String query) {
        List<Doctor> active = repo.findByActiveTrueOrderByName();
        String q = normalise(query);
        if (q.isEmpty()) {
            if (active.size() == 1) return active.get(0);
            throw new BusinessRuleException("Which doctor? Available: " + names(active));
        }
        List<Doctor> hits = active.stream()
                .filter(d -> {
                    String n = normalise(d.getName());
                    String s = d.getSpecialization().toLowerCase(Locale.ROOT);
                    return n.contains(q) || q.contains(n) || s.contains(q) || q.contains(s);
                })
                .toList();
        if (hits.size() == 1) return hits.get(0);
        if (hits.isEmpty()) throw new NotFoundException("No doctor matches '" + query + "'. Available: " + names(active));
        throw new BusinessRuleException("More than one doctor matches '" + query + "': " + names(hits));
    }

    private static String normalise(String s) {
        if (s == null) return "";
        return s.toLowerCase(Locale.ROOT).replaceAll("\\b(dr|doctor|dr\\.)\\b\\.?", " ").replaceAll("[^a-z ]", " ")
                .replaceAll("\\s+", " ").trim();
    }

    private static String names(List<Doctor> l) {
        return String.join(", ", l.stream().map(d -> d.getName() + " (" + d.getSpecialization() + ")").toList());
    }
}
