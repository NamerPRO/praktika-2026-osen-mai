package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtLegacyHeapLeak13 {
    private ExtLegacyHeapLeak13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_LEGACY_HEAP_LEAK_EXTRA_13", "leak", "LegacyHeapLeakExtra")
                .description("Legacy heap leak PersistenceContextShutdownHookRetention (old228 PersistenceContext + ShutdownHookLeak): paced-payload (~38 MiB) удерживается persistence context первого уровня, а батчи по 1 MiB дополнительно захватываются shutdown hook-ами; heap растёт; страта high.")
                .expected("heapUsed/oldGen растут примерно на 38 MiB; регистрируется ~30–40 shutdown hooks, удерживающих батчи; threadCount/metaspace/offheap стабильны во время окна.")
                .expectedGrowthPattern("heap_stepwise:+38MiB_persistence_context+hooks (PersistenceContextShutdownHookRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: ступенчатый устойчивый рост heapUsed/oldGen; threads/metaspace стабильны; retention покажет persistence context/shutdown hooks.")
                .retentionMechanism("PersistenceContextShutdownHookRetention: список context удерживает все payload-чанки; кроме того, батчи удерживаются зарегистрированными shutdown hook-ами, которые не снимаются.")
                .classificationRationale("Контекст первого уровня не очищается, а hook-и удерживают копии батчей до завершения JVM; рост heap не ограничен и сохраняется до конца окна.")
                .leakTypes("heap_retention,persistence_context_leak,shutdown_hook_leak")
                .combination("single_retention_mechanism:PersistenceContextShutdownHookRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230073L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "PersistenceContextShutdownHookRetention")
                .param("mechanism", "ExtLegacyHeapLeakMechanisms.PersistenceContextShutdownHookRetention")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.02322)
                .param("churn_target_mibps", 3.67678)
                .param("churnBytes", 60240)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 38.0)
                .param("chunkMinBytes", 4096)
                .param("chunkMaxBytes", 131072)
                .param("batchMiB", 1.0)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtLegacyHeapLeakMechanisms.PersistenceContextShutdownHookRetention())
                .build();
    }
}
