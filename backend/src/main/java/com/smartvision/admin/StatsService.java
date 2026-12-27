package com.smartvision.admin;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

/** Totaux anonymes, tous comptes réunis. Les sessions sans fichier (CREEE) ne sont pas des analyses. */
@Service
class StatsService {
    record Users(long total, long disabled, long active) {
    }

    record Day(LocalDate date, long image, long video, long live, long failed) {
    }

    record Count(String name, long count) {
    }

    record Model(String version, long sessions, Double avgLatencyMs) {
    }

    record Stats(int days, Users users, List<Day> perDay, List<Count> classes, List<Count> alerts, List<Model> models) {
    }

    private static final String FIRST_DAY = "(date_trunc('day', now() at time zone :zone) - (:days - 1) * interval '1 day')";
    private static final String IN_PERIOD = "s.status <> 'CREEE' and s.started_at >= " + FIRST_DAY + " at time zone :zone";

    private final JdbcClient db;
    private final String zone;

    StatsService(JdbcClient db, @Value("${app.stats-zone}") String zone) {
        this.db = db;
        this.zone = zone;
    }

    /** Une seule transaction : tous les totaux décrivent le même instant. */
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    Stats compute(int days) {
        var users = query("select count(*), count(*) filter (where not enabled), (select count(distinct s.user_id)"
                + " from analysis_sessions s where " + IN_PERIOD + ") from users", days)
                .query((rs, n) -> new Users(rs.getLong(1), rs.getLong(2), rs.getLong(3))).single();
        var perDay = query("""
                select d::date, count(s.id) filter (where s.analysis_type = 'IMAGE'),
                       count(s.id) filter (where s.analysis_type = 'VIDEO'),
                       count(s.id) filter (where s.analysis_type = 'LIVE'),
                       count(s.id) filter (where s.status = 'ECHEC')
                from generate_series(%s, date_trunc('day', now() at time zone :zone), interval '1 day') d
                left join analysis_sessions s on s.status <> 'CREEE'
                     and s.started_at >= d at time zone :zone
                     and s.started_at < (d + interval '1 day') at time zone :zone
                group by d order by d""".formatted(FIRST_DAY), days)
                .query((rs, n) -> new Day(rs.getObject(1, LocalDate.class), rs.getLong(2), rs.getLong(3),
                        rs.getLong(4), rs.getLong(5))).list();
        var classes = query("select x.class_name, count(*) from detections x join analysis_sessions s on s.id = x.session_id"
                + " where " + IN_PERIOD + " group by 1 order by 2 desc, 1 limit 10", days).query(StatsService::count).list();
        var alerts = query("select x.level, count(*) from alerts x join analysis_sessions s on s.id = x.session_id"
                + " where " + IN_PERIOD + " group by 1 order by 2 desc, 1", days).query(StatsService::count).list();
        var models = query("select s.model_version, count(*), avg(s.avg_latency_ms) from analysis_sessions s"
                + " where s.model_version is not null and " + IN_PERIOD + " group by 1 order by max(s.started_at) desc", days)
                .query((rs, n) -> new Model(rs.getString(1), rs.getLong(2), rs.getObject(3, Double.class))).list();
        return new Stats(days, users, perDay, classes, alerts, models);
    }

    private JdbcClient.StatementSpec query(String sql, int days) {
        return db.sql(sql).param("zone", zone).param("days", days);
    }

    private static Count count(ResultSet rs, int n) throws SQLException {
        return new Count(rs.getString(1), rs.getLong(2));
    }
}
