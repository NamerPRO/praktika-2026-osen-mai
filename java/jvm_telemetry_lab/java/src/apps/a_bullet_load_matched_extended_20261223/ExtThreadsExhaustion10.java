package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsExhaustion10 {
    private ExtThreadsExhaustion10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_RESOURCE_EXHAUSTION_10", "resource_exhaustion", "ThreadsResourceExhaustion")
                .description("Resource exhaustion PhaserCyclicBarrierDeadlock: два daemon-потока ожидают друг друга на двух разных Phaser(2) в циклическом порядке и навсегда паркуются в WAITING; monitor deadlock может не детектироваться; страта medium.")
                .expected("threadCount +2 стабилен, waitingCount≥2 и waitedCountTotal растут; deadlockedCount может быть 0 (Phaser использует park, не монитор); heap/metaspace/offheap стабильны; управление отвечает.")
                .expectedGrowthPattern("threads_phaser_cyclic_wait_constant (PhaserCyclicBarrierDeadlock)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается threads-сигнал по waitingCount/waitedCountTotal и стабильному threadCount; deadlockedCount может быть 0; память стабильна; /health,/state,/scenario/stop,/shutdown отвечают.")
                .retentionMechanism("PhaserCyclicBarrierDeadlock: потоки удерживаются статическими ссылками и навсегда паркуются в Phaser.arriveAndAwaitAdvance() на двух разных барьерах; память не растёт.")
                .classificationRationale("Взаимоблокировка/истощение потоков без утечки памяти; число потоков ограничено двумя; метка 0.")
                .leakTypes("")
                .combination("resource_exhaustion:PhaserCyclicBarrierDeadlock(threads deadlock)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230100L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "resource_exhaustion")
                .param("variant", "PhaserCyclicBarrierDeadlock")
                .param("mechanism", "ExtThreadsExhaustionMechanisms.PhaserCyclicBarrierDeadlock")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.2)
                .param("churnBytes", 38448)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("parties", 2)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsExhaustionMechanisms.PhaserCyclicBarrierDeadlock())
                .build();
    }
}
