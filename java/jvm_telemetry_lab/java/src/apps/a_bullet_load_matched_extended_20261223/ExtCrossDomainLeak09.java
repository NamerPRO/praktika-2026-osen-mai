package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCrossDomainLeak09 {
    private ExtCrossDomainLeak09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_CROSS_DOMAIN_LEAK_09", "leak", "CrossDomainLeak")
                .description("Cross-domain leak MappedRegionsAndHeapFragmentation (native;heap): private-mapped регионы по 1 MiB с частичным освобождением каждого 5-го (net ~28 MiB) плюс фрагментированные heap-чанки переменного размера (~26 MiB); страта medium.")
                .expected("mappedMemoryMiB/mappedCapacityMiB и native/container RSS растут примерно на 28 MiB net; heapUsed/oldGen растут примерно на 26 MiB чанками 64–256 KiB; threads/metaspace стабильны.")
                .expectedGrowthPattern("mapped+heap_two_phase:+28MiB_mapped_net+26MiB_heap (MappedRegionsAndHeapFragmentation)")
                .expectedMemoryDomain("native,heap")
                .expectedDetection("Ожидается комбинированный сигнал native+heap: рост mapped-памяти/container RSS и heapUsed/oldGen; threads/metaspace стабильны; частичное освобождение не даёт плато.")
                .retentionMechanism("MappedRegionsAndHeapFragmentation: 4 из 5 mapped-регионов остаются в списке (5-й освобождается для фрагментации), heap-чанки удерживаются списком; вытеснения нет.")
                .classificationRationale("Net-рост и mapped, и heap памяти положителен и монотонен; фрагментирующее частичное освобождение не ограничивает удержание.")
                .leakTypes("native_retention,mapped_buffer_leak,native_fragmentation,heap_retention")
                .combination("combined_retention:MappedRegionsAndHeapFragmentation(native+heap)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230054L)
                .param("load_band", "medium")
                .param("domain", "native;heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "MappedRegionsAndHeapFragmentation")
                .param("mechanism", "ExtCrossDomainLeakMechanisms.MappedRegionsAndHeapFragmentation")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.01589)
                .param("churn_target_mibps", 1.98411)
                .param("churnBytes", 38528)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("targetMappedMiB", 28.0)
                .param("targetHeapMiB", 26.0)
                .param("mapChunkBytes", 1048576)
                .param("heapChunkMinBytes", 65536)
                .param("heapChunkMaxBytes", 262144)
                .param("releaseEvery", 5)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCrossDomainLeakMechanisms.MappedRegionsAndHeapFragmentation())
                .build();
    }
}
