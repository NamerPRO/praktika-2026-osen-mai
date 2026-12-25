package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign13 {
    private ExtOffheapBenign13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_13", "benign", "OffheapBenign")
                .description("Offheap benign TempDirectSpikeRelease: периодический временный пик direct-памяти 28 MiB (накопление 40 с, удержание 80 с, освобождение через Cleaner), цикл 300 с; страта high.")
                .expected("directMemoryMiB/directCapacityMiB колеблются 0→~28 MiB→0 каждый цикл; cycles растёт; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_benign_temp_direct_spike_release (TempDirectSpikeRelease)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Устойчивого роста direct-памяти не ожидается: периодический пик с полным освобождением через Cleaner; direct-канал benign; threads/heap стабильны.")
                .retentionMechanism("TempDirectSpikeRelease: прямые буферы удерживаются только в фазе hold, затем все освобождаются Cleaner-ом; пик ограничен 28 MiB.")
                .classificationRationale("Временный пик ограничен и полностью освобождается каждый период; удержания нет.")
                .leakTypes("")
                .combination("bounded_direct_spike:TempDirectSpikeRelease+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230118L)
                .param("load_band", "high")
                .param("domain", "offheap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "TempDirectSpikeRelease")
                .param("mechanism", "ExtOffheapBenignMechanisms.TempDirectSpikeRelease")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.7)
                .param("churnBytes", 60621)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("spikeMiB", 28.0)
                .param("chunkMiB", 2.0)
                .param("accumulateSec", 40.0)
                .param("holdSec", 80.0)
                .param("periodSec", 300.0)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.TempDirectSpikeRelease())
                .build();
    }
}
