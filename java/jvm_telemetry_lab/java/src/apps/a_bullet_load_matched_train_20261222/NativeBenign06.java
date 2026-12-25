package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign06 {
    private NativeBenign06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_06", "benign", "native_benign")
                .description("Native benign MappedTempWindowRelease: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки low.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_temp_mapped_window_hold_then_unmap")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedTempWindowRelease: временное окно отображения 24 MiB: map+touch, удержание 100 с, освобождение Cleaner; цикл 300 с.")
                .classificationRationale("Объём offheap ограничен сверху (windowMiB=24, holdSec=100, periodSec=300; после удержания регионы освобождаются); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedTempWindowRelease+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220106L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedTempWindowRelease")
                .param("mechanism", "NativeBenignMechanisms.MappedTempWindowRelease")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.6)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.3)
                .param("churnBytes", 27263)
                .param("target_mean_rps", 50.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("windowMiB", 24.0)
                .param("holdSec", 100.0)
                .param("periodSec", 300.0)
                .param("chunkMiB", 2)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(40.8071, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedTempWindowRelease())
                .build();
    }
}
