package com.clinic.agent.web;

import com.clinic.agent.dto.Dtos.AnalyticsSummary;
import com.clinic.agent.dto.Dtos.PatientDto;
import com.clinic.agent.dto.Dtos.PatientRequest;
import com.clinic.agent.service.AnalyticsService;
import com.clinic.agent.service.ClinicInfoService;
import com.clinic.agent.service.PatientService;
import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
@RequiredArgsConstructor
public class MiscController {
    private final PatientService patients;
    private final ClinicInfoService clinicInfo;
    private final AnalyticsService analytics;

    @GetMapping("/patients")
    public List<PatientDto> patients() {
        return patients.list();
    }

    @PostMapping("/patients")
    @ResponseStatus(HttpStatus.CREATED)
    public PatientDto create(@Valid @RequestBody PatientRequest r) {
        return patients.create(r);
    }

    @GetMapping("/patients/search")
    public List<PatientDto> search(@RequestParam String phone) {
        return patients.searchByPhone(phone);
    }

    @GetMapping("/clinic-info")
    public Map<String, Object> info(@RequestParam String topic) {
        return clinicInfo.get(topic);
    }

    @GetMapping("/analytics/summary")
    public AnalyticsSummary summary() {
        return analytics.summary();
    }
}
