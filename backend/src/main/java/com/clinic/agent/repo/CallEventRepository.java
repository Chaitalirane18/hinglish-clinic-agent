package com.clinic.agent.repo;

import com.clinic.agent.domain.CallEvent;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CallEventRepository extends JpaRepository<CallEvent, UUID> {
    List<CallEvent> findBySessionIdOrderBySeq(UUID sessionId);

    @Query("select coalesce(max(e.seq), 0) from CallEvent e where e.sessionId = :sid")
    int maxSeq(@Param("sid") UUID sessionId);
}
