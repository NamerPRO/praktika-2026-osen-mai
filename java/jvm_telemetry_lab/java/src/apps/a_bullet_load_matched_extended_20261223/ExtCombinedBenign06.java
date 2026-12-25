package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCombinedBenign06 {
    private ExtCombinedBenign06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_COMBINED_BENIGN_06", "benign", "CombinedBenign")
                .description("Combined benign BoundedLruCacheWithThreadPool (heap;threads): bounded LRU-кэш заполняется до 36 MiB (9216×4 KiB) за 360 с и далее только читается/касается; фиксированный пул из 4 daemon-потоков с bounded-очередью 256; страта medium.")
                .expected("heapUsed/oldGen растут до плато ~36 MiB за 360 с и стабилизируются; threadCount/daemonThreadCount ограничены (4 потока пула + App workers); deadlockedCount=0; offheap/metaspace стабильны.")
                .expectedGrowthPattern("heap_fill_then_plateau+bounded_threads (BoundedLruCacheWithThreadPool)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Устойчивого роста heap и потоков не ожидается: выход на плато кэша и ограниченный threadCount; deadlockedCount=0; оба канала benign.")
                .retentionMechanism("BoundedLruCacheWithThreadPool: LRU-кэш с removeEldestEntry(size()>maxEntries) и target-плато 36 MiB; пул ограничен poolSize, задачи короткие, stop() очищает кэш и гасит пул.")
                .classificationRationale("Кэш и пул ограничены проектной ёмкостью; после заполнения новых значений не создаётся, потоки не растут.")
                .leakTypes("")
                .combination("bounded_cache+bounded_thread_pool:BoundedLruCacheWithThreadPool+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230126L)
                .param("load_band", "medium")
                .param("domain", "heap;threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "BoundedLruCacheWithThreadPool")
                .param("mechanism", "ExtCombinedBenignMechanisms.BoundedLruCacheWithThreadPool")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.06115)
                .param("churn_target_mibps", 1.97885)
                .param("churnBytes", 57638)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 36.0)
                .param("valueBytes", 4096)
                .param("maxEntries", 9216)
                .param("keySpace", 36864)
                .param("poolSize", 4)
                .param("queueCapacity", 256)
                .param("taskKiB", 1)
                .param("taskSleepMs", 5.0)
                .param("windowSec", 360.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCombinedBenignMechanisms.BoundedLruCacheWithThreadPool())
                .build();
    }
}
