package com.clinic.agent.config;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import org.springframework.stereotype.Component;

/** All timestamps are stored in UTC; the business timezone is Asia/Kolkata. */
@Component
public class ClinicTime {
    private final ZoneId zone;
    private final Clock clock;

    public ClinicTime(AppProperties props, Clock clock) {
        this.zone = ZoneId.of(props.timezone());
        this.clock = clock;
    }

    public ZoneId zone() {
        return zone;
    }

    public Instant now() {
        return clock.instant();
    }

    public LocalDate today() {
        return LocalDate.ofInstant(clock.instant(), zone);
    }

    public Instant toInstant(LocalDate date, LocalTime time) {
        return date.atTime(time).atZone(zone).toInstant();
    }

    public LocalDate localDate(Instant i) {
        return LocalDate.ofInstant(i, zone);
    }

    public LocalTime localTime(Instant i) {
        return i.atZone(zone).toLocalTime();
    }
}
