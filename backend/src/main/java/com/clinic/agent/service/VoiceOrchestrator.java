package com.clinic.agent.service;

import com.clinic.agent.config.ClinicTime;
import com.clinic.agent.domain.CallEvent.Kind;
import com.clinic.agent.domain.CallSession.Outcome;
import com.clinic.agent.dto.Dtos.ActionDto;
import com.clinic.agent.dto.Dtos.AgentRequest;
import com.clinic.agent.dto.Dtos.AgentResponse;
import com.clinic.agent.dto.Dtos.HistoryMessage;
import com.clinic.agent.dto.Dtos.SttResponse;
import com.clinic.agent.dto.Dtos.Timings;
import com.clinic.agent.dto.Dtos.ToolCall;
import com.clinic.agent.dto.Dtos.TtsResponse;
import com.clinic.agent.dto.Dtos.TurnResponse;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

/**
 * One voice turn: audio -> /stt -> /agent (tool-call loop executed here, against the real services) -> /tts.
 * The ai-service never touches the database; every side effect happens in this class via {@link ToolExecutor}.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class VoiceOrchestrator {
    static final int MAX_ROUNDS = 4;
    static final String APOLOGY =
            "Maaf kijiye, abhi system mein thodi dikkat hai. Kripya thodi der baad dobara try karein.";
    static final String NOT_HEARD = "Mujhe aapki awaaz clear nahi aayi. Kya aap dobara bol sakte hain?";

    private final AiClient ai;
    private final ToolExecutor tools;
    private final CallSessionService sessions;
    private final ClinicTime time;
    private final ObjectMapper mapper;
    private final MeterRegistry metrics;

    /** @param text transcript already produced by the browser's speech recognition; when present STT is skipped. */
    public TurnResponse turn(UUID sessionId, MultipartFile audio, String text) {
        sessions.getActive(sessionId);
        long t0 = System.nanoTime();
        long sttMs = 0, llmMs = 0, ttsMs = 0;

        // 1. STT
        String transcript;
        if (text != null && !text.isBlank()) {
            transcript = text.trim();
        } else try {
            if (audio == null || audio.isEmpty()) throw new IllegalArgumentException("audio or text is required");
            long s0 = System.nanoTime();
            SttResponse stt = ai.stt(audio.getBytes(), audio.getOriginalFilename() == null ? "audio.webm" : audio.getOriginalFilename());
            sttMs = ms(s0);
            transcript = stt == null || stt.text() == null ? "" : stt.text().trim();
            record("stt", sttMs);
        } catch (IOException | RuntimeException e) {
            log.error("STT failed for session {}", sessionId, e);
            return degraded(sessionId, "", sttMs, t0);
        }
        if (transcript.isBlank()) {
            return reply(sessionId, "", NOT_HEARD, List.of(), null, sttMs, 0, t0, false);
        }

        // 2. Agent loop
        sessions.addEvent(sessionId, Kind.USER_TEXT, Map.of("text", transcript), (int) sttMs, null, null);
        List<HistoryMessage> working = new ArrayList<>(sessions.history(sessionId));
        working.remove(working.size() - 1); // the service appends user_text itself on the first call
        String pendingUser = transcript;
        List<ActionDto> actions = new ArrayList<>();
        Outcome outcome = null;
        String replyText = null;
        try {
            for (int round = 0; round < MAX_ROUNDS && replyText == null; round++) {
                long l0 = System.nanoTime();
                AgentResponse r = ai.agent(new AgentRequest(working, pendingUser, time.today().toString(), ToolExecutor.TOOL_NAMES));
                llmMs += ms(l0);
                if (!pendingUser.isBlank()) {
                    working.add(new HistoryMessage("user", pendingUser, null, null, null));
                    pendingUser = "";
                }
                List<ToolCall> calls = r.toolCalls() == null ? List.of() : r.toolCalls();
                if (calls.isEmpty()) {
                    replyText = r.replyText() == null ? "" : r.replyText().trim();
                    break;
                }
                for (ToolCall raw : calls) {
                    ToolCall tc = new ToolCall(raw.id() == null ? UUID.randomUUID().toString() : raw.id(), raw.name(),
                            raw.arguments() == null ? Map.of() : raw.arguments());
                    working.add(new HistoryMessage("assistant", "", List.of(tc), null, null));
                    sessions.addEvent(sessionId, Kind.TOOL_CALL, payload("id", tc.id(), "name", tc.name(), "arguments", tc.arguments()), null, null, null);
                    long x0 = System.nanoTime();
                    Map<String, Object> result = tools.execute(tc.name(), tc.arguments(), sessionId);
                    record("tool", ms(x0));
                    boolean ok = Boolean.TRUE.equals(result.get("ok"));
                    sessions.addEvent(sessionId, Kind.TOOL_RESULT, payload("id", tc.id(), "name", tc.name(), "result", result), null, null, null);
                    working.add(new HistoryMessage("tool", json(result), null, tc.id(), tc.name()));
                    actions.add(new ActionDto(tc.name(), tc.arguments(), result, ok));
                    outcome = nextOutcome(outcome, tc.name(), ok);
                    if (tc.name().equals("book_appointment")) {
                        metrics.counter("voice.booking", "result", ok ? "success" : "failure").increment();
                    }
                }
            }
        } catch (RuntimeException e) {
            log.error("Agent failed for session {}", sessionId, e);
            return degraded(sessionId, transcript, sttMs, t0);
        }
        record("llm", llmMs);
        if (replyText == null || replyText.isBlank()) replyText = APOLOGY;
        if (outcome != null) sessions.setOutcome(sessionId, outcome);
        return reply(sessionId, transcript, replyText, actions, outcome, sttMs, llmMs, t0, true);
    }

    private static Outcome nextOutcome(Outcome cur, String tool, boolean ok) {
        if (!ok) return cur;
        return switch (tool) {
            case "book_appointment" -> Outcome.BOOKED;
            case "reschedule_appointment" -> Outcome.RESCHEDULED;
            case "cancel_appointment" -> Outcome.CANCELLED;
            default -> cur == null ? Outcome.INFO_ONLY : cur;
        };
    }

    private TurnResponse degraded(UUID sessionId, String transcript, long sttMs, long t0) {
        sessions.setOutcome(sessionId, Outcome.FAILED);
        return reply(sessionId, transcript, APOLOGY, List.of(), Outcome.FAILED, sttMs, 0, t0, true);
    }

    private TurnResponse reply(UUID sessionId, String transcript, String text, List<ActionDto> actions, Outcome outcome,
            long sttMs, long llmMs, long t0, boolean speak) {
        long ttsMs = 0;
        String audio = null;
        try {
            long s0 = System.nanoTime();
            TtsResponse tts = ai.tts(text);
            ttsMs = ms(s0);
            audio = tts == null ? null : tts.audioBase64();
            record("tts", ttsMs);
        } catch (RuntimeException e) {
            log.warn("TTS failed, replying with text only: {}", e.getMessage());
        }
        long total = ms(t0);
        sessions.addEvent(sessionId, Kind.AGENT_TEXT, payload("text", text, "totalMs", total), null, (int) llmMs, (int) ttsMs);
        record("total", total);
        var s = sessions.get(sessionId);
        return new TurnResponse(transcript, text, audio, actions, s.getOutcome(), new Timings(sttMs, llmMs, ttsMs, total));
    }

    private void record(String stage, long millis) {
        Timer.builder("voice.stage").tag("stage", stage).publishPercentileHistogram().register(metrics)
                .record(Duration.ofMillis(millis));
    }

    private static long ms(long startNanos) {
        return (System.nanoTime() - startNanos) / 1_000_000;
    }

    private static Map<String, Object> payload(Object... kv) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (int i = 0; i < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
        return m;
    }

    private String json(Object o) {
        try {
            return mapper.writeValueAsString(o);
        } catch (JsonProcessingException e) {
            return "{}";
        }
    }
}
