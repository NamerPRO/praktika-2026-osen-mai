package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign23 {
    private NativeBenign23() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_23", "benign", "native_benign")
                .description("Native benign DirectSlabWarmup: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки high.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_direct_slab_warmup_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectSlabWarmup: слэбы direct-памяти по 2 MiB, набираемые за 240 с до 28 MiB, затем плато.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=28, chunkMiB=2; после заполнения только касание); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectSlabWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220123L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectSlabWarmup")
                .param("mechanism", "NativeBenignMechanisms.DirectSlabWarmup")
                .param("load_profile", "accelerated")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.04)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.74)
                .param("churnBytes", 40851)
                .param("target_mean_rps", 96.0)
                .param("profile_mean_factor", 1.39274)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 28.0)
                .param("chunkMiB", 2)
                .param("windowSec", 240.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.accelerated(0.0004, 1.4))
                .load(68.9288, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectSlabWarmup())
                .build();
    }
}
