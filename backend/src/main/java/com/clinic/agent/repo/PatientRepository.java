package com.clinic.agent.repo;

import com.clinic.agent.domain.Patient;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PatientRepository extends JpaRepository<Patient, UUID> {
    List<Patient> findByPhoneContainingOrderByName(String phone);

    List<Patient> findByPhone(String phone);
}
