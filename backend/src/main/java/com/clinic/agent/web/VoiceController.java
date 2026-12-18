package com.clinic.agent.web;

import com.clinic.agent.domain.CallSession;
import com.clinic.agent.dto.Dtos.StartSessionResponse;
import com.clinic.agent.dto.Dtos.TurnResponse;
import com.clinic.agent.dto.Dtos.VoiceSessionDetail;
import com.clinic.agent.dto.Dtos.VoiceSessionDto;
import com.clinic.agent.config.AppProperties;
import com.clinic.agent.service.CallSessionService;
import com.clinic.agent.service.VoiceOrchestrator;
import java.util.List;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/voice/sessions")
@RequiredArgsConstructor
public class VoiceController {
    private final CallSessionService sessions;
    private final VoiceOrchestrator orchestrator;
    private final AppProperties props;

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public StartSessionResponse start() {
        CallSession s = sessions.start();
        return new StartSessionResponse(s.getId(), s.getStartedAt(),
                "Namaste! Main Maya hoon, " + props.clinic().name() + " ki assistant. Appointment book karni hai, ya timing aur fees jaanni hain? Bataiye, main madad karti hoon.");
    }

    @PostMapping(value = "/{id}/turn", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public TurnResponse turn(@PathVariable UUID id,
            @RequestPart(value = "audio", required = false) MultipartFile audio,
            @RequestParam(value = "text", required = false) String text) {
        return orchestrator.turn(id, audio, text);
    }

    @PostMapping("/{id}/end")
    public VoiceSessionDto end(@PathVariable UUID id) {
        return sessions.end(id);
    }

    @GetMapping
    public List<VoiceSessionDto> list(@RequestParam(defaultValue = "50") int limit) {
        return sessions.list(limit);
    }

    @GetMapping("/{id}")
    public VoiceSessionDetail detail(@PathVariable UUID id) {
        return sessions.detail(id);
    }
}
