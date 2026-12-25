package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign03 {
    private NativeBenign03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_03", "benign", "native_benign")
                .description("Native benign MappedRingBounded: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки low.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_bounded_mapped_ring_fill_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedRingBounded: кольцо из фиксированного числа отображённых регионов (40 MiB), заполняемое за 300 с и переиспользуемое.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=40, chunkMiB=2; число регионов фиксировано); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedRingBounded+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220103L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedRingBounded")
                .param("mechanism", "NativeBenignMechanisms.MappedRingBounded")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.4)
                .param("churnBytes", 40778)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 40.0)
                .param("chunkMiB", 2)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedRingBounded())
                .build();
    }
}
