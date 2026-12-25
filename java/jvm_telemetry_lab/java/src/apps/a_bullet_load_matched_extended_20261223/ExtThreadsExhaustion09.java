package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsExhaustion09 {
    private ExtThreadsExhaustion09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_RESOURCE_EXHAUSTION_09", "resource_exhaustion", "ThreadsResourceExhaustion")
                .description("Resource exhaustion ThreadStarvationSlowHandlers: onRequest спит longOps×slowMs (2×1200 мс) короткими слайсами, сериализуя App-воркеры; очередь запросов растёт, RPS падает, но threadCount и память не растут; /scenario/stop прерывает сон; страта medium.")
                .expected("threadCount/daemonThreadCount стабильны, deadlockedCount=0; measured rps падает, queue_depth растёт; heapUsed/oldGen без устойчивого роста; HTTP-управление отвечает.")
                .expectedGrowthPattern("threads_starvation_queue_growth_no_memory_growth (ThreadStarvationSlowHandlers)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие сигнала памяти/потоков: threadCount стабилен, deadlockedCount=0, heap/metaspace/offheap стабильны; наблюдается падение RPS и рост queue_depth (thread starvation).")
                .retentionMechanism("ThreadStarvationSlowHandlers: медленные обработчики занимают потоки пула на longOps×slowMs; объектов сверх очереди App не удерживается, рост памяти отсутствует.")
                .classificationRationale("Истощение пропускной способности/потоков без утечки памяти: число потоков и heap ограничены; метка 0.")
                .leakTypes("")
                .combination("resource_exhaustion:ThreadStarvationSlowHandlers(threads starvation)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230099L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "resource_exhaustion")
                .param("variant", "ThreadStarvationSlowHandlers")
                .param("mechanism", "ExtThreadsExhaustionMechanisms.ThreadStarvationSlowHandlers")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.0)
                .param("churnBytes", 38836)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("longOps", 2)
                .param("slowMs", 1200.0)
                .param("sliceMs", 100.0)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsExhaustionMechanisms.ThreadStarvationSlowHandlers())
                .build();
    }
}
