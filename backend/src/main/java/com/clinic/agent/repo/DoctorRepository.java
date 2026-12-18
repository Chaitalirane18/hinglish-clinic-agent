package com.clinic.agent.repo;

import com.clinic.agent.domain.Doctor;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface DoctorRepository extends JpaRepository<Doctor, UUID> {
    List<Doctor> findByActiveTrueOrderByName();
}
