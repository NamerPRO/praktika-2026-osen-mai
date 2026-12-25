package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign14 {
    private ExtOffheapBenign14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_14", "benign", "OffheapBenign")
                .description("Offheap benign DirectSlabWarmup: direct-слэбы по 4 MiB прогреваются до 40 MiB за 420 с, затем только касание/переиспользование; stop() освобождает; страта high.")
                .expected("directMemoryMiB/directCapacityMiB растут до плато ~40 MiB за 420 с и далее не растут; touches растёт; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_benign_direct_slab_warmup_plateau (DirectSlabWarmup)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Устойчивого неограниченного роста offheap не ожидается: плато ~40 MiB после 420 с; direct-канал benign; threads/heap стабильны.")
                .retentionMechanism("DirectSlabWarmup: число слэбов ограничено целевым объёмом 40 MiB; после прогрева новые слэбы не выделяются, только touch существующих.")
                .classificationRationale("Прогрев до фиксированной ёмкости с последующим плато; вытеснения/утечки нет.")
                .leakTypes("")
                .combination("bounded_direct_slabs:DirectSlabWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230119L)
                .param("load_band", "high")
                .param("domain", "offheap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "DirectSlabWarmup")
                .param("mechanism", "ExtOffheapBenignMechanisms.DirectSlabWarmup")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.6)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.3)
                .param("churnBytes", 48060)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("slabMiB", 40.0)
                .param("slabChunkMiB", 4.0)
                .param("windowSec", 420.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.001, 450.0))
                .load(72.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.DirectSlabWarmup())
                .build();
    }
}
