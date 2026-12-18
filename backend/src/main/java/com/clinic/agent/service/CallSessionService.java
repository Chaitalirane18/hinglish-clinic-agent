package com.clinic.agent.service;

import com.clinic.agent.domain.CallEvent;
import com.clinic.agent.domain.CallEvent.Kind;
import com.clinic.agent.domain.CallSession;
import com.clinic.agent.domain.CallSession.Outcome;
import com.clinic.agent.dto.Dtos.CallEventDto;
import com.clinic.agent.dto.Dtos.HistoryMessage;
import com.clinic.agent.dto.Dtos.ToolCall;
import com.clinic.agent.dto.Dtos.VoiceSessionDetail;
import com.clinic.agent.dto.Dtos.VoiceSessionDto;
import com.clinic.agent.repo.CallEventRepository;
import com.clinic.agent.repo.CallSessionRepository;
import com.clinic.agent.service.Errors.BusinessRuleException;
import com.clinic.agent.service.Errors.NotFoundException;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class CallSessionService {
    private final CallSessionRepository sessions;
    private final CallEventRepository events;
    private final EventPublisher publisher;
    private final ObjectMapper mapper;

    @Transactional
    public CallSession start() {
        CallSession s = new CallSession();
        s.setStartedAt(Instant.now());
        return sessions.save(s);
    }

    @Transactional(readOnly = true)
    public CallSession get(UUID id) {
        return sessions.findById(id).orElseThrow(() -> new NotFoundException("Call session not found"));
    }

    @Transactional(readOnly = true)
    public CallSession getActive(UUID id) {
        CallSession s = get(id);
        if (s.getEndedAt() != null) throw new BusinessRuleException("This call has already ended");
        return s;
    }

    @Transactional
    public VoiceSessionDto end(UUID id) {
        CallSession s = get(id);
        if (s.getEndedAt() == null) {
            s.setEndedAt(Instant.now());
            if (s.getOutcome() == null) s.setOutcome(Outcome.INFO_ONLY);
            sessions.save(s);
            publisher.session(id, "SESSION_ENDED", VoiceSessionDto.of(s));
        }
        return VoiceSessionDto.of(s);
    }

    @Transactional
    public void setOutcome(UUID id, Outcome outcome) {
        CallSession s = get(id);
        s.setOutcome(outcome);
        sessions.save(s);
    }

    @Transactional(readOnly = true)
    public List<VoiceSessionDto> list(int limit) {
        return sessions.findAllByOrderByStartedAtDesc(PageRequest.of(0, Math.min(Math.max(limit, 1), 200)))
                .stream().map(VoiceSessionDto::of).toList();
    }

    @Transactional(readOnly = true)
    public VoiceSessionDetail detail(UUID id) {
        return new VoiceSessionDetail(VoiceSessionDto.of(get(id)),
                events.findBySessionIdOrderBySeq(id).stream().map(CallEventDto::of).toList());
    }

    @Transactional
    public CallEventDto addEvent(UUID sessionId, Kind kind, Map<String, Object> payload, Integer stt, Integer llm, Integer tts) {
        CallEvent e = new CallEvent();
        e.setSessionId(sessionId);
        e.setSeq(events.maxSeq(sessionId) + 1);
        e.setKind(kind);
        e.setPayload(payload);
        e.setSttMs(stt);
        e.setLlmMs(llm);
        e.setTtsMs(tts);
        CallEventDto dto = CallEventDto.of(events.save(e));
        publisher.session(sessionId, kind.name(), dto);
        return dto;
    }

    /** Rebuilds the LLM conversation from stored events (USER_TEXT, TOOL_CALL, TOOL_RESULT, AGENT_TEXT). */
    @Transactional(readOnly = true)
    @SuppressWarnings("unchecked")
    public List<HistoryMessage> history(UUID sessionId) {
        List<HistoryMessage> out = new ArrayList<>();
        for (CallEvent e : events.findBySessionIdOrderBySeq(sessionId)) {
            Map<String, Object> p = e.getPayload();
            switch (e.getKind()) {
                case USER_TEXT -> out.add(new HistoryMessage("user", String.valueOf(p.get("text")), null, null, null));
                case AGENT_TEXT -> out.add(new HistoryMessage("assistant", String.valueOf(p.get("text")), null, null, null));
                case TOOL_CALL -> out.add(new HistoryMessage("assistant", "",
                        List.of(new ToolCall((String) p.get("id"), (String) p.get("name"),
                                (Map<String, Object>) p.get("arguments"))), null, null));
                case TOOL_RESULT -> out.add(new HistoryMessage("tool", json(p.get("result")), null,
                        (String) p.get("id"), (String) p.get("name")));
            }
        }
        return out;
    }

    private String json(Object o) {
        try {
            return mapper.writeValueAsString(o);
        } catch (JsonProcessingException e) {
            return "{}";
        }
    }
}
