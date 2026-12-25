package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCrossDomainLeak03 {
    private ExtCrossDomainLeak03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_CROSS_DOMAIN_LEAK_03", "leak", "CrossDomainLeak")
                .description("Cross-domain leak DirectBufferAndHeapCollectionGrowth (offheap;heap): DirectByteBufferLeak (paced ~24 MiB direct) сочетается со StaticCollectionGrowth (paced ~30 MiB heap byte[] в статическом списке); страта low.")
                .expected("heapUsed/oldGen растут примерно на 30 MiB и directMemoryMiB/directCapacityMiB — на 24 MiB; метаspace и threadCount стабильны.")
                .expectedGrowthPattern("heap+offheap_sawtooth:+30MiB_heap+24MiB_direct (DirectBufferAndHeapCollectionGrowth)")
                .expectedMemoryDomain("offheap,heap")
                .expectedDetection("Ожидается комбинированный сигнал heap+offheap: одновременный устойчивый рост heapUsed/oldGen и directMemoryMiB/directCapacityMiB/container RSS; threads/metaspace стабильны.")
                .retentionMechanism("DirectBufferAndHeapCollectionGrowth: прямой список удерживает direct-буферы без Cleaner, а статический список — heap byte[]-чанки; вытеснения нет.")
                .classificationRationale("Оба канала памяти растут монотонно и не ограничены проектной ёмкостью; удерживаемые объекты достижимы до конца окна.")
                .leakTypes("heap_retention,static_collection_growth,native_retention,direct_buffer_leak")
                .combination("combined_retention:DirectBufferAndHeapCollectionGrowth(offheap+heap)+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230048L)
                .param("load_band", "low")
                .param("domain", "offheap;heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "DirectBufferAndHeapCollectionGrowth")
                .param("mechanism", "ExtCrossDomainLeakMechanisms.DirectBufferAndHeapCollectionGrowth")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.018)
                .param("churn_target_mibps", 1.382)
                .param("churnBytes", 40254)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("targetHeapMiB", 30.0)
                .param("targetDirectMiB", 24.0)
                .param("chunkMinBytes", 262144)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCrossDomainLeakMechanisms.DirectBufferAndHeapCollectionGrowth())
                .build();
    }
}
