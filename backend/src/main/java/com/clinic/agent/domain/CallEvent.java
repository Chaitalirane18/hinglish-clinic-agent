package com.clinic.agent.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Table;
import java.util.Map;
import java.util.UUID;
import lombok.Getter;
import lombok.Setter;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "call_events")
@Getter
@Setter
public class CallEvent extends BaseEntity {
    public enum Kind { USER_TEXT, AGENT_TEXT, TOOL_CALL, TOOL_RESULT }

    @Column(name = "session_id", nullable = false)
    private UUID sessionId;

    @Column(nullable = false)
    private int seq;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Kind kind;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(nullable = false, columnDefinition = "jsonb")
    private Map<String, Object> payload;

    @Column(name = "stt_ms")
    private Integer sttMs;

    @Column(name = "llm_ms")
    private Integer llmMs;

    @Column(name = "tts_ms")
    private Integer ttsMs;
}
