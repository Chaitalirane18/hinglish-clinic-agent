package com.clinic.agent.service;

import com.clinic.agent.config.ClinicTime;
import com.clinic.agent.dto.Dtos.AnalyticsSummary;
import com.clinic.agent.dto.Dtos.DayCount;
import com.clinic.agent.dto.Dtos.StageLatency;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class AnalyticsService {
    private static final String WINDOW = "now() - interval '30 days'";
    private final JdbcTemplate jdbc;
    private final ClinicTime time;

    @Transactional(readOnly = true)
    public AnalyticsSummary summary() {
        Long today = jdbc.queryForObject("select count(*) from call_sessions where started_at >= ?", Long.class,
                java.sql.Timestamp.from(time.toInstant(time.today(), LocalTime.MIN)));

        // Success rate = sessions that completed an action / sessions that attempted one (INFO_ONLY excluded).
        Map<String, Object> row = jdbc.queryForMap("""
                select count(*) filter (where outcome in ('BOOKED','RESCHEDULED','CANCELLED')) as ok,
                       count(*) filter (where outcome is not null and outcome <> 'INFO_ONLY') as attempted
                from call_sessions where started_at > """ + WINDOW);
        long ok = ((Number) row.get("ok")).longValue();
        long attempted = ((Number) row.get("attempted")).longValue();

        Map<String, StageLatency> stages = new LinkedHashMap<>();
        stages.put("stt", stage("stt_ms"));
        stages.put("llm", stage("llm_ms"));
        stages.put("tts", stage("tts_ms"));
        stages.put("total", stage("(payload->>'totalMs')::numeric"));
        Double avg = jdbc.queryForObject("select avg((payload->>'totalMs')::numeric)::float8 from call_events where kind='AGENT_TEXT' and created_at > "
                + WINDOW, Double.class);

        Map<String, Object> ns = jdbc.queryForMap("""
                select count(*) filter (where status = 'NO_SHOW') as ns,
                       count(*) filter (where status in ('NO_SHOW','COMPLETED')) as done from appointments""");
        long nsCount = ((Number) ns.get("ns")).longValue();
        long done = ((Number) ns.get("done")).longValue();

        List<DayCount> perDay = jdbc.query("""
                select to_char((started_at at time zone 'Asia/Kolkata')::date, 'YYYY-MM-DD') as d, count(*) as c
                from call_sessions where started_at > now() - interval '14 days' group by 1 order by 1""",
                (rs, i) -> new DayCount(rs.getString("d"), rs.getLong("c")));

        return new AnalyticsSummary(today == null ? 0 : today, attempted == 0 ? 0 : (double) ok / attempted,
                avg == null ? 0 : avg, stages.get("total").p95(), done == 0 ? 0 : (double) nsCount / done, perDay, stages);
    }

    private StageLatency stage(String expr) {
        String col = expr.startsWith("(") ? expr : expr;
        Map<String, Object> r = jdbc.queryForMap("select percentile_cont(0.5) within group (order by " + col + ")::float8 as p50,"
                + " percentile_cont(0.95) within group (order by " + col + ")::float8 as p95"
                + " from call_events where " + col + " is not null and created_at > " + WINDOW);
        return new StageLatency(num(r.get("p50")), num(r.get("p95")));
    }

    private static double num(Object o) {
        return o == null ? 0 : ((Number) o).doubleValue();
    }
}
