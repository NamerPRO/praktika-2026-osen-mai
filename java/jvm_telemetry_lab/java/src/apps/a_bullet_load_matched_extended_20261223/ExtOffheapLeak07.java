package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapLeak07 {
    private ExtOffheapLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_LEAK_07", "leak", "OffheapLeak")
                .description("Offheap leak MappedBufferRegionLeak: MappedByteBuffer-регионы приватного temp-файла (по 1 MiB) отображаются, касаются по страницам и удерживаются списком; рост ~24 MiB с задержкой 300 с; страта medium.")
                .expected("mappedCount/mappedMemoryMiB/mappedCapacityMiB (и native/container RSS) растут примерно на 24 MiB после 300 с; heap и metaspace стабильны, threadCount стабилен.")
                .expectedGrowthPattern("offheap_delayed:+24MiB_mapped_over_1800s (MappedBufferRegionLeak)")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("Ожидается сигнал offheap/native-домена: рост mappedMemoryMiB/mappedCapacityMiB и container RSS; heap/metaspace/threads без устойчивого роста.")
                .retentionMechanism("MappedBufferRegionLeak: регионы MappedByteBuffer достижимы из списка; приватные отображения затрагивают страницы и не размаппируются до конца окна.")
                .classificationRationale("Отображённая память не освобождается и растёт монотонно после задержки; объём не ограничен проектной ёмкостью.")
                .leakTypes("native_retention,mapped_buffer_leak,offheap_retention")
                .combination("single_retention_mechanism:MappedBufferRegionLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230022L)
                .param("load_band", "medium")
                .param("domain", "offheap;native")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "MappedBufferRegionLeak")
                .param("mechanism", "ExtOffheapLeakMechanisms.MappedBufferRegionLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.16)
                .param("churnBytes", 53927)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 24.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapLeakMechanisms.MappedBufferRegionLeak())
                .build();
    }
}
