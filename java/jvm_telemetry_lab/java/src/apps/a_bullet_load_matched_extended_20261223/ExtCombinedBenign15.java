package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCombinedBenign15 {
    private ExtCombinedBenign15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_COMBINED_BENIGN_15", "benign", "CombinedBenign")
                .description("Combined benign BoundedCacheMappedWindowDirectPool (native;offheap;heap): bounded LRU heap-кэш до 24 MiB (6144×4 KiB) за 300 с, bounded direct-пул до 12 MiB за 180 с, периодическое mapped-окно 12 MiB (30 с набор, 60 с удержание, release через Cleaner; цикл 240 с); страта high.")
                .expected("heapUsed/oldGen выходят на плато ~24 MiB; directMemoryMiB ~12 MiB плато; mappedMemoryMiB колеблются 0→12 MiB→0; threadCount/metaspace стабильны.")
                .expectedGrowthPattern("heap_plateau+direct_plateau+mapped_window_release (BoundedCacheMappedWindowDirectPool)")
                .expectedMemoryDomain("native,offheap,heap")
                .expectedDetection("Устойчивого роста ни по одному каналу не ожидается: heap и direct на плато, mapped возвращается к 0 каждый цикл, threadCount стабилен; все три канала benign.")
                .retentionMechanism("BoundedCacheMappedWindowDirectPool: LRU-кэш ограничен maxEntries и target-плато, direct-пул ограничен 12 MiB, mapped-окно ограничено 12 MiB и освобождается каждый период; stop() всё освобождает.")
                .classificationRationale("Каждая структура имеет проектный предел по объёму и времени удержания; после прогрева/освобождения рост прекращается.")
                .leakTypes("")
                .combination("bounded_cache+mapped_window+direct_pool:BoundedCacheMappedWindowDirectPool+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230135L)
                .param("load_band", "high")
                .param("domain", "native;offheap;heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "BoundedCacheMappedWindowDirectPool")
                .param("mechanism", "ExtCombinedBenignMechanisms.BoundedCacheMappedWindowDirectPool")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.0144)
                .param("churn_target_mibps", 3.5856)
                .param("churnBytes", 46997)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("cachePlateauMiB", 24.0)
                .param("cacheValueBytes", 4096)
                .param("cacheMaxEntries", 6144)
                .param("cacheKeySpace", 24576)
                .param("cacheFillWindowSec", 300.0)
                .param("directTargetMiB", 12.0)
                .param("directChunkMinBytes", 1048576)
                .param("directChunkMaxBytes", 2097152)
                .param("directFillWindowSec", 180.0)
                .param("mapWindowMiB", 12.0)
                .param("mapChunkMiB", 2.0)
                .param("mapAccumulateSec", 30.0)
                .param("mapHoldSec", 60.0)
                .param("mapPeriodSec", 240.0)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCombinedBenignMechanisms.BoundedCacheMappedWindowDirectPool())
                .build();
    }
}
