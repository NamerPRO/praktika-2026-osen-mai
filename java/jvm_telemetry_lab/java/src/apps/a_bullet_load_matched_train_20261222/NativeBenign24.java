package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign24 {
    private NativeBenign24() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_24", "benign", "native_benign")
                .description("Native benign MappedSegmentWarmup: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки high.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_mapped_segment_warmup_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedSegmentWarmup: прогрев сегментов отображения до 48 MiB за 300 с, затем плато.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=48, chunkMiB=4; число сегментов ограничено); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedSegmentWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220124L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedSegmentWarmup")
                .param("mechanism", "NativeBenignMechanisms.MappedSegmentWarmup")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.7)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.4)
                .param("churnBytes", 34280)
                .param("target_mean_rps", 104.0)
                .param("profile_mean_factor", 1.0686)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 48.0)
                .param("chunkMiB", 4)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.015, 300.0))
                .load(97.3236, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedSegmentWarmup())
                .build();
    }
}
