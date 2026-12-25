package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCombinedBenign13 {
    private ExtCombinedBenign13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_COMBINED_BENIGN_13", "benign", "CombinedBenign")
                .description("Combined benign ReusedHttpClientAndThreadPoolNormal (threads;native): один переиспользуемый HttpClient + bounded daemon-пул из 4 потоков + фиксированный пул из 8 direct-буферов по 256 KiB (2 MiB), выдаваемых/возвращаемых на запрос; страта high.")
                .expected("threadCount/daemonThreadCount ограничены (≤4 потока пула + служебные); directMemoryMiB стабильно ~2 MiB (буферы созданы на старте и возвращаются); heap без устойчивого роста.")
                .expectedGrowthPattern("threads_bounded+direct_pool_return (ReusedHttpClientAndThreadPoolNormal)")
                .expectedMemoryDomain("threads,native")
                .expectedDetection("Устойчивого роста threads/native не ожидается: threadCount ограничен, direct-память стабильна ~2 MiB, deadlockedCount=0; heap стабилен.")
                .retentionMechanism("ReusedHttpClientAndThreadPoolNormal: HttpClient создаётся один раз, пул ограничен; direct-буферы фиксированного пула возвращаются после касания; stop() закрывает клиент/пул и освобождает direct-буферы.")
                .classificationRationale("Все ресурсы ограничены проектной ёмкостью и переиспользуются; удержания нет.")
                .leakTypes("")
                .combination("bounded_http_client+thread_pool+direct_pool:ReusedHttpClientAndThreadPoolNormal+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230133L)
                .param("load_band", "high")
                .param("domain", "threads;native")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "ReusedHttpClientAndThreadPoolNormal")
                .param("mechanism", "ExtCombinedBenignMechanisms.ReusedHttpClientAndThreadPoolNormal")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.07031)
                .param("churn_target_mibps", 3.62969)
                .param("churnBytes", 59469)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("poolSize", 4)
                .param("queueCapacity", 256)
                .param("taskKiB", 1)
                .param("taskSleepMs", 4.0)
                .param("directPoolBuffers", 8)
                .param("directBufferKiB", 256)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCombinedBenignMechanisms.ReusedHttpClientAndThreadPoolNormal())
                .build();
    }
}
