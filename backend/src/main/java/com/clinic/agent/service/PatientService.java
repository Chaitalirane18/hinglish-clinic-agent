package com.clinic.agent.service;

import com.clinic.agent.domain.Patient;
import com.clinic.agent.dto.Dtos.PatientDto;
import com.clinic.agent.dto.Dtos.PatientRequest;
import com.clinic.agent.repo.PatientRepository;
import com.clinic.agent.service.Errors.BusinessRuleException;
import com.clinic.agent.service.Errors.NotFoundException;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class PatientService {
    private final PatientRepository repo;

    /** Digits only, last 10 digits (drops +91 / 0 prefixes). */
    public static String normalisePhone(String raw) {
        String d = raw == null ? "" : raw.replaceAll("\\D", "");
        if (d.length() < 10) throw new BusinessRuleException("A valid 10-digit phone number is required");
        return d.substring(d.length() - 10);
    }

    @Transactional(readOnly = true)
    public List<PatientDto> list() {
        return repo.findAll().stream().map(PatientDto::of).toList();
    }

    @Transactional(readOnly = true)
    public List<PatientDto> searchByPhone(String phone) {
        String q = phone == null ? "" : phone.replaceAll("\\D", "");
        return repo.findByPhoneContainingOrderByName(q).stream().map(PatientDto::of).toList();
    }

    @Transactional(readOnly = true)
    public Patient get(UUID id) {
        return repo.findById(id).orElseThrow(() -> new NotFoundException("Patient not found"));
    }

    @Transactional
    public PatientDto create(PatientRequest r) {
        Patient p = new Patient();
        p.setName(r.name().trim());
        p.setPhone(normalisePhone(r.phone()));
        if (r.languagePref() != null && !r.languagePref().isBlank()) p.setLanguagePref(r.languagePref());
        return PatientDto.of(repo.save(p));
    }

    /** Used by the voice agent: reuse a patient with the same phone and name, otherwise create. */
    @Transactional
    public Patient findOrCreate(String name, String phone) {
        String ph = normalisePhone(phone);
        String n = name == null ? "" : name.trim();
        if (n.isEmpty()) throw new BusinessRuleException("Patient name is required");
        return repo.findByPhone(ph).stream()
                .filter(p -> p.getName().equalsIgnoreCase(n))
                .findFirst()
                .orElseGet(() -> {
                    Patient p = new Patient();
                    p.setName(n);
                    p.setPhone(ph);
                    return repo.save(p);
                });
    }
}
