package com.clinic.agent.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.Instant;
import lombok.Getter;
import lombok.Setter;

@Entity
@Table(name = "call_sessions")
@Getter
@Setter
public class CallSession extends BaseEntity {
    public enum Outcome { BOOKED, RESCHEDULED, CANCELLED, INFO_ONLY, FAILED }

    @Column(name = "started_at", nullable = false)
    private Instant startedAt = Instant.now();

    @Column(name = "ended_at")
    private Instant endedAt;

    @Enumerated(EnumType.STRING)
    private Outcome outcome;

    @ManyToOne
    @JoinColumn(name = "patient_id")
    private Patient patient;
}
