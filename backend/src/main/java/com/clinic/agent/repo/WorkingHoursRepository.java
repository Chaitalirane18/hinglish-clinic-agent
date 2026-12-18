package com.clinic.agent.repo;

import com.clinic.agent.domain.WorkingHours;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.transaction.annotation.Transactional;

public interface WorkingHoursRepository extends JpaRepository<WorkingHours, UUID> {
    List<WorkingHours> findByDoctorIdAndDayOfWeekOrderByStartTime(UUID doctorId, int dayOfWeek);

    List<WorkingHours> findByDoctorIdOrderByDayOfWeekAscStartTimeAsc(UUID doctorId);

    @Transactional
    void deleteByDoctorId(UUID doctorId);
}
