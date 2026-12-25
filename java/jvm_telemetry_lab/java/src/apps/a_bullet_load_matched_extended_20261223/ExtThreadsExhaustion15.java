package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsExhaustion15 {
    private ExtThreadsExhaustion15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_RESOURCE_EXHAUSTION_15", "resource_exhaustion", "ThreadsResourceExhaustion")
                .description("Resource exhaustion PhaserCyclicBarrierDeadlock: два daemon-потока ожидают друг друга на двух разных Phaser(2) в циклическом порядке и навсегда паркуются в WAITING; monitor deadlock может не детектироваться; страта high.")
                .expected("threadCount +2 стабилен, waitingCount≥2 и waitedCountTotal растут; deadlockedCount может быть 0 (Phaser использует park, не монитор); heap/metaspace/offheap стабильны; управление отвечает.")
                .expectedGrowthPattern("threads_phaser_cyclic_wait_constant (PhaserCyclicBarrierDeadlock)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается threads-сигнал по waitingCount/waitedCountTotal и стабильному threadCount; deadlockedCount может быть 0; память стабильна; /health,/state,/scenario/stop,/shutdown отвечают.")
                .retentionMechanism("PhaserCyclicBarrierDeadlock: потоки удерживаются статическими ссылками и навсегда паркуются в Phaser.arriveAndAwaitAdvance() на двух разных барьерах; память не растёт.")
                .classificationRationale("Взаимоблокировка/истощение потоков без утечки памяти; число потоков ограничено двумя; метка 0.")
                .leakTypes("")
                .combination("resource_exhaustion:PhaserCyclicBarrierDeadlock(threads deadlock)+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230105L)
                .param("load_band", "high")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "resource_exhaustion")
                .param("variant", "PhaserCyclicBarrierDeadlock")
                .param("mechanism", "ExtThreadsExhaustionMechanisms.PhaserCyclicBarrierDeadlock")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.6)
                .param("churnBytes", 47186)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("parties", 2)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsExhaustionMechanisms.PhaserCyclicBarrierDeadlock())
                .build();
    }
}
