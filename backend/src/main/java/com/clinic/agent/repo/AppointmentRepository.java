package com.clinic.agent.repo;

import com.clinic.agent.domain.Appointment;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AppointmentRepository
        extends JpaRepository<Appointment, UUID>, JpaSpecificationExecutor<Appointment> {

    @Query("""
            select a from Appointment a
            where a.doctor.id = :doctorId and a.status = com.clinic.agent.domain.Appointment.Status.BOOKED
              and a.startsAt < :to and a.endsAt > :from
            """)
    List<Appointment> findBookedOverlapping(
            @Param("doctorId") UUID doctorId, @Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            select a from Appointment a
            where a.patient.id = :patientId and a.status = com.clinic.agent.domain.Appointment.Status.BOOKED
              and a.startsAt > :after order by a.startsAt
            """)
    List<Appointment> findUpcomingForPatient(@Param("patientId") UUID patientId, @Param("after") Instant after);
}
