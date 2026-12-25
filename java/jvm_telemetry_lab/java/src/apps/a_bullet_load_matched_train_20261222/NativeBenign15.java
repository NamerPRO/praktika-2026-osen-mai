package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign15 {
    private NativeBenign15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_15", "benign", "native_benign")
                .description("Native benign MappedSegmentWarmup: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки medium.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_delayed_mapped_segment_warmup_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedSegmentWarmup: отложенный прогрев сегментов отображения до 32 MiB (120 с пауза, затем 120 с заполнение).")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=32, chunkMiB=2; число сегментов ограничено); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedSegmentWarmup+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220115L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedSegmentWarmup")
                .param("mechanism", "NativeBenignMechanisms.MappedSegmentWarmup")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.6)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.3)
                .param("churnBytes", 33496)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 32.0)
                .param("chunkMiB", 2)
                .param("windowSec", 240.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 120.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(72.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedSegmentWarmup())
                .build();
    }
}
