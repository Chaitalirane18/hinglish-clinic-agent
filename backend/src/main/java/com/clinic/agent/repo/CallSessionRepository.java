package com.clinic.agent.repo;

import com.clinic.agent.domain.CallSession;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CallSessionRepository extends JpaRepository<CallSession, UUID> {
    java.util.List<CallSession> findAllByOrderByStartedAtDesc(org.springframework.data.domain.Pageable pageable);
}
