package com.clinic.agent.service;

import com.clinic.agent.dto.Dtos.AgentRequest;
import com.clinic.agent.dto.Dtos.AgentResponse;
import com.clinic.agent.dto.Dtos.SttResponse;
import com.clinic.agent.dto.Dtos.TtsRequest;
import com.clinic.agent.dto.Dtos.TtsResponse;
import java.util.function.Supplier;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

/** HTTP client for the Python ai-service. Timeouts come from config; one retry on I/O timeout. */
@Service
@RequiredArgsConstructor
@Slf4j
public class AiClient {
    private final RestClient http;

    private <T> T withRetry(String what, Supplier<T> call) {
        try {
            return call.get();
        } catch (ResourceAccessException e) {
            log.warn("ai-service {} timed out / unreachable, retrying once: {}", what, e.getMessage());
            return call.get();
        }
    }

    public SttResponse stt(byte[] audio, String filename) {
        return withRetry("stt", () -> {
            MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
            parts.add("file", new ByteArrayResource(audio) {
                @Override
                public String getFilename() {
                    return filename;
                }
            });
            return http.post().uri("/stt").contentType(MediaType.MULTIPART_FORM_DATA).body(parts)
                    .retrieve().body(SttResponse.class);
        });
    }

    public AgentResponse agent(AgentRequest req) {
        return withRetry("agent", () -> http.post().uri("/agent").contentType(MediaType.APPLICATION_JSON).body(req)
                .retrieve().body(AgentResponse.class));
    }

    public TtsResponse tts(String text) {
        return withRetry("tts", () -> http.post().uri("/tts").contentType(MediaType.APPLICATION_JSON)
                .body(new TtsRequest(text)).retrieve().body(TtsResponse.class));
    }
}
