package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign14 {
    private NativeBenign14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_14", "benign", "native_benign")
                .description("Native benign MappedTempWindowRelease: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки medium.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_temp_mapped_window_hold_then_unmap")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("MappedTempWindowRelease: временное окно отображения 32 MiB: удержание 140 с, освобождение Cleaner; цикл 450 с.")
                .classificationRationale("Объём offheap ограничен сверху (windowMiB=32, holdSec=140, periodSec=450; освобождение после удержания); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:MappedTempWindowRelease+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220114L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "MappedTempWindowRelease")
                .param("mechanism", "NativeBenignMechanisms.MappedTempWindowRelease")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.4)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.1)
                .param("churnBytes", 33364)
                .param("target_mean_rps", 66.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("windowMiB", 32.0)
                .param("holdSec", 140.0)
                .param("periodSec", 450.0)
                .param("chunkMiB", 4)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(53.8653, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.MappedTempWindowRelease())
                .build();
    }
}
