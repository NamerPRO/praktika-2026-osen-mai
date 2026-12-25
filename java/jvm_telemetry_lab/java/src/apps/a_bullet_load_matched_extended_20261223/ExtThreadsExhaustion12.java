package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsExhaustion12 {
    private ExtThreadsExhaustion12() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_RESOURCE_EXHAUSTION_12", "resource_exhaustion", "ThreadsResourceExhaustion")
                .description("Resource exhaustion ConcurrentHashMapComputeDeadlock: два daemon-потока входят в compute() двух разных ConcurrentHashMap и через latch-барьер пытаются захватить бинлоки друг друга в обратном порядке; детерминированный deadlock; страта high.")
                .expected("deadlockedCount=2 (monitor/ownable deadlock внутри CHM.compute), blockedCountTotal растёт; threadCount +2 стабилен; heap/metaspace/offheap без устойчивого роста.")
                .expectedGrowthPattern("threads_chm_deadlock_constant (ConcurrentHashMapComputeDeadlock)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: deadlockedCount≥2, monitor/ownable deadlocked counts >0, blockedCountTotal растёт; heap стабилен; /health,/state,/scenario/stop,/shutdown отвечают.")
                .retentionMechanism("ConcurrentHashMapComputeDeadlock: два daemon-потока детерминированно входят в циклическую блокировку бинлоков CHM через compute(); потоки не завершаются, но новых потоков/памяти не создаётся.")
                .classificationRationale("Истощение/дедлок потоков без утечки памяти: память и число потоков ограничены константой; метка 0.")
                .leakTypes("")
                .combination("resource_exhaustion:ConcurrentHashMapComputeDeadlock(threads deadlock)+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230102L)
                .param("load_band", "high")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "resource_exhaustion")
                .param("variant", "ConcurrentHashMapComputeDeadlock")
                .param("mechanism", "ExtThreadsExhaustionMechanisms.ConcurrentHashMapComputeDeadlock")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.54)
                .param("churnBytes", 66285)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("sleepMs", 20.0)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsExhaustionMechanisms.ConcurrentHashMapComputeDeadlock())
                .build();
    }
}
