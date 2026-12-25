package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign07 {
    private ExtOffheapBenign07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_07", "benign", "OffheapBenign")
                .description("Offheap benign MappedBufferReleasedWindow: периодическое окно mapped-памяти 24 MiB (накопление 60 с, удержание 90 с, release через Cleaner), цикл 360 с; heap/metaspace/threadCount стабильны; страта medium.")
                .expected("mappedMemoryMiB/mappedCapacityMiB периодически растут до ~24 MiB и возвращаются к 0 после release; cycles растёт; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_benign_mapped_window_accumulate_hold_release (MappedBufferReleasedWindow)")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("Устойчивого роста mapped-памяти не ожидается: пила 0→24 MiB→0 с полным освобождением каждый цикл; mapped-канал benign; heap/threads стабильны.")
                .retentionMechanism("MappedBufferReleasedWindow: регионы удерживаются только на фазу hold, затем освобождаются через Cleaner и temp-файл переиспользуется; окно ограничено 24 MiB.")
                .classificationRationale("Объём и время удержания ограничены периодом; память возвращается к baseline каждый цикл.")
                .leakTypes("")
                .combination("bounded_mapped_window:MappedBufferReleasedWindow+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230112L)
                .param("load_band", "medium")
                .param("domain", "offheap;native")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "MappedBufferReleasedWindow")
                .param("mechanism", "ExtOffheapBenignMechanisms.MappedBufferReleasedWindow")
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
                .param("windowMiB", 24.0)
                .param("chunkMiB", 2.0)
                .param("accumulateSec", 60.0)
                .param("holdSec", 90.0)
                .param("periodSec", 360.0)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.MappedBufferReleasedWindow())
                .build();
    }
}
