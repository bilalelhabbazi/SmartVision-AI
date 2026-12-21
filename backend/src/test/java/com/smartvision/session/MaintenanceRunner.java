package com.smartvision.session;

import org.springframework.stereotype.Component;

/** Donne aux tests l'accès aux tâches planifiées. */
@Component
public class MaintenanceRunner {
    private final MaintenanceJobs jobs;

    MaintenanceRunner(MaintenanceJobs jobs) {
        this.jobs = jobs;
    }

    public void closeAbandonedSessions() {
        jobs.closeAbandonedSessions();
    }

    public void purgeExpiredData() {
        jobs.purgeExpiredData();
    }
}
