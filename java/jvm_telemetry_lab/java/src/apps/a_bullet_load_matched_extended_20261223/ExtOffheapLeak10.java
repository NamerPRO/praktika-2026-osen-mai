package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapLeak10 {
    private ExtOffheapLeak10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_LEAK_10", "leak", "OffheapLeak")
                .description("Offheap leak MappedAndDirectPartialReleaseCache: гибридный кэш истории из direct и mapped-буферов по 1 MiB; каждый 5-й буфер освобождается (частичный release), остальные удерживаются; net-рост ~40 MiB; страта medium.")
                .expected("Несмотря на частичное освобождение каждого 5-го буфера, direct/mapped memory растут монотонно примерно на 40 MiB net; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_two_phase:+40MiB_net_hybrid_partial_release (MappedAndDirectPartialReleaseCache)")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("Ожидается сигнал offheap/native-домена: устойчивый рост direct+mapped памяти и container RSS; частичный release не выводит на плато; threads стабильны.")
                .retentionMechanism("MappedAndDirectPartialReleaseCache: 4 из каждых 5 буферов (чередуя direct и private-mapped) остаются в списке history; освобождается только каждый 5-й, поэтому net-объём неограниченно растёт.")
                .classificationRationale("Частичное освобождение маскирует утечку, но положительный net-прирост сохраняется до конца окна и не ограничен проектной ёмкостью.")
                .leakTypes("native_retention,direct_mapped_hybrid_leak,partial_release_leak,offheap_retention")
                .combination("single_retention_mechanism:MappedAndDirectPartialReleaseCache+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230025L)
                .param("load_band", "medium")
                .param("domain", "offheap;native")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "MappedAndDirectPartialReleaseCache")
                .param("mechanism", "ExtOffheapLeakMechanisms.MappedAndDirectPartialReleaseCache")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.2)
                .param("churnBytes", 38448)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 40.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("releaseEvery", 5)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapLeakMechanisms.MappedAndDirectPartialReleaseCache())
                .build();
    }
}
