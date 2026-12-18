package com.clinic.agent.service;

import com.clinic.agent.config.AppProperties;
import com.clinic.agent.domain.Doctor;
import com.clinic.agent.repo.DoctorRepository;
import com.clinic.agent.service.Errors.BusinessRuleException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class ClinicInfoService {
    private final AppProperties props;
    private final DoctorRepository doctors;

    @Transactional(readOnly = true)
    public Map<String, Object> get(String topic) {
        String t = topic == null ? "" : topic.toLowerCase(Locale.ROOT).trim();
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("clinic", props.clinic().name());
        out.put("topic", t);
        switch (t) {
            case "timings" -> {
                out.put("timings", "Monday to Saturday, 10:00 AM to 1:00 PM and 2:00 PM to 6:00 PM. Closed on Sunday.");
                out.put("timezone", props.timezone());
            }
            case "fees" -> {
                List<Doctor> active = doctors.findByActiveTrueOrderByName();
                out.put("fees", active.stream().map(d -> Map.of(
                        "doctor", d.getName(), "specialization", d.getSpecialization(),
                        "consultation_fee_inr", d.getConsultationFee())).toList());
            }
            case "location" -> out.put("address", props.clinic().address());
            default -> throw new BusinessRuleException("Unknown topic '" + topic + "'. Use timings, fees or location.");
        }
        return out;
    }
}
