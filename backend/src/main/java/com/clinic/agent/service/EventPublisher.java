package com.clinic.agent.service;

import java.util.Map;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Service;

/** Pushes live events to STOMP subscribers (/topic/sessions/{id}, /topic/appointments). */
@Service
@RequiredArgsConstructor
public class EventPublisher {
    private final SimpMessagingTemplate ws;

    public void session(UUID sessionId, String type, Object data) {
        ws.convertAndSend("/topic/sessions/" + sessionId, Map.of("type", type, "data", data));
    }

    public void appointment(String type, Object data) {
        ws.convertAndSend("/topic/appointments", Map.of("type", type, "data", data));
    }
}
