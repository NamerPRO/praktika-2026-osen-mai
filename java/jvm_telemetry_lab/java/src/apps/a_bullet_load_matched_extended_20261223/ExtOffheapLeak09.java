package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapLeak09 {
    private ExtOffheapLeak09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_LEAK_09", "leak", "OffheapLeak")
                .description("Offheap leak DirectSliceViewRetention: родительские direct-буферы по 2 MiB касаются, из них удерживаются только slice-представления по 16 KiB, которые не дают освободить родителя; рост ~36 MiB; страта medium.")
                .expected("directMemoryMiB/directCapacityMiB растут (удерживаются через slice attachment) примерно на 36 MiB; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_bursty:+36MiB_slice_pinned_parents (DirectSliceViewRetention)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Ожидается сигнал offheap-домена: рост directMemoryMiB/directCapacityMiB при малом числе видимых slice-объектов; heap/metaspace/threads стабильны.")
                .retentionMechanism("DirectSliceViewRetention: список хранит только slice-представления; каждое представление удерживает родительский direct-буфер целиком, поэтому Cleaner родителя не срабатывает.")
                .classificationRationale("Удержание небольшого представления приводит к неограниченному удержанию крупных родительских буферов; рост offheap монотонен.")
                .leakTypes("native_retention,direct_slice_view_leak,offheap_retention")
                .combination("single_retention_mechanism:DirectSliceViewRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230024L)
                .param("load_band", "medium")
                .param("domain", "offheap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "DirectSliceViewRetention")
                .param("mechanism", "ExtOffheapLeakMechanisms.DirectSliceViewRetention")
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
                .param("targetMiB", 36.0)
                .param("parentBytes", 2097152)
                .param("sliceBytes", 16384)
                .param("chunkMinBytes", 2097152)
                .param("chunkMaxBytes", 2097152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapLeakMechanisms.DirectSliceViewRetention())
                .build();
    }
}
