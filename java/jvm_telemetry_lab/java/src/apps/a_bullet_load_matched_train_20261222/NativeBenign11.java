package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign11 {
    private NativeBenign11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_11", "benign", "native_benign")
                .description("Native benign MappedRingBounded: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки medium.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_bursty_mapped_ring_fill_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedRingBounded: кольцо отображённых регионов 56 MiB, заполняемое пачками за 420 с и переиспользуемое.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=56, chunkMiB=4; фиксированное число регионов); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedRingBounded+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220111L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedRingBounded")
                .param("mechanism", "NativeBenignMechanisms.MappedRingBounded")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.56)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.26)
                .param("churnBytes", 49370)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 56.0)
                .param("chunkMiB", 4)
                .param("windowSec", 420.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(48.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedRingBounded())
                .build();
    }
}
