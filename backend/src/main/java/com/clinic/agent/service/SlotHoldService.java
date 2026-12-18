package com.clinic.agent.service;

import com.clinic.agent.config.AppProperties;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

/**
 * Short-lived (default 120 s) soft locks on a doctor+time slot, kept in Redis, so two callers on the phone
 * are not offered the same slot. The DB exclusion constraint remains the source of truth: if Redis is down this
 * service FAILS OPEN (holds are skipped for 10 s) and correctness is still guaranteed by the database.
 */
@Service
@Slf4j
public class SlotHoldService {
    private static final Duration BACKOFF = Duration.ofSeconds(10);

    private final StringRedisTemplate redis;
    private final Duration ttl;
    private volatile Instant downUntil = Instant.EPOCH;

    public SlotHoldService(StringRedisTemplate redis, AppProperties props) {
        this.redis = redis;
        this.ttl = Duration.ofSeconds(props.slotHoldSeconds());
    }

    static String key(UUID doctorId, Instant start) {
        return "hold:" + doctorId + ":" + start.getEpochSecond();
    }

    private boolean redisUp() {
        return Instant.now().isAfter(downUntil);
    }

    private void markDown(RuntimeException e) {
        downUntil = Instant.now().plus(BACKOFF);
        log.warn("Redis unavailable, slot holds disabled for {}s: {}", BACKOFF.toSeconds(), e.getMessage());
    }

    /** @return true if the slot is now held by (or was already held by) {@code holder}. */
    public boolean tryHold(UUID doctorId, Instant start, String holder) {
        if (!redisUp() || holder == null) return true;
        try {
            String k = key(doctorId, start);
            if (Boolean.TRUE.equals(redis.opsForValue().setIfAbsent(k, holder, ttl))) return true;
            if (holder.equals(redis.opsForValue().get(k))) {
                redis.expire(k, ttl);
                return true;
            }
            return false;
        } catch (RuntimeException e) {
            markDown(e);
            return true;
        }
    }

    public boolean heldByOther(UUID doctorId, Instant start, String holder) {
        if (!redisUp()) return false;
        try {
            String v = redis.opsForValue().get(key(doctorId, start));
            return v != null && !v.equals(holder);
        } catch (RuntimeException e) {
            markDown(e);
            return false;
        }
    }

    public void release(UUID doctorId, Instant start, String holder) {
        if (!redisUp()) return;
        try {
            String k = key(doctorId, start);
            if (holder == null || holder.equals(redis.opsForValue().get(k))) redis.delete(k);
        } catch (RuntimeException e) {
            markDown(e);
        }
    }

    public int ttlSeconds() {
        return (int) ttl.toSeconds();
    }
}
