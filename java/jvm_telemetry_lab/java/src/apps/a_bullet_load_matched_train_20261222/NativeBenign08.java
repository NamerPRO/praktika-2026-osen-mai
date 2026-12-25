package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign08 {
    private NativeBenign08() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_08", "benign", "native_benign")
                .description("Native benign DirectSlabWarmup: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки low.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_direct_slab_stepwise_warmup_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectSlabWarmup: слэбы direct-памяти по 2 MiB, набираемые ступенями до 44 MiB за 300 с, затем плато.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=44, chunkMiB=2; после заполнения новые буферы не выделяются); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectSlabWarmup+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220108L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectSlabWarmup")
                .param("mechanism", "NativeBenignMechanisms.DirectSlabWarmup")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.62)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.32)
                .param("churnBytes", 23069)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 44.0)
                .param("chunkMiB", 2)
                .param("windowSec", 300.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 5)
                .profile(GrowthProfile.constant())
                .load(60.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectSlabWarmup())
                .build();
    }
}
