package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign22 {
    private NativeBenign22() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_22", "benign", "native_benign")
                .description("Native benign MappedTempWindowRelease: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки high.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_temp_mapped_window_hold_then_unmap")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedTempWindowRelease: временное окно отображения 16 MiB: удержание 80 с, освобождение Cleaner; цикл 600 с.")
                .classificationRationale("Объём offheap ограничен сверху (windowMiB=16, holdSec=80, periodSec=600; освобождение после удержания); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedTempWindowRelease+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220122L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedTempWindowRelease")
                .param("mechanism", "NativeBenignMechanisms.MappedTempWindowRelease")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.74)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.44)
                .param("churnBytes", 40990)
                .param("target_mean_rps", 88.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("windowMiB", 16.0)
                .param("holdSec", 80.0)
                .param("periodSec", 600.0)
                .param("chunkMiB", 2)
                .profile(GrowthProfile.constant())
                .load(88.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedTempWindowRelease())
                .build();
    }
}
