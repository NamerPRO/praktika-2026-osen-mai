package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign25 {
    private NativeBenign25() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_25", "benign", "native_benign")
                .description("Native benign DirectPoolBounded: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки high.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_small_direct_pool_fill_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectPoolBounded: небольшой пул direct-буферов 16 MiB, заполняемый за 90 с и переиспользуемый.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=16, chunkMiB=1; ёмкость фиксирована); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectPoolBounded+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220125L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectPoolBounded")
                .param("mechanism", "NativeBenignMechanisms.DirectPoolBounded")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.86)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.56)
                .param("churnBytes", 33330)
                .param("target_mean_rps", 112.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 16.0)
                .param("chunkMiB", 1)
                .param("windowSec", 90.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(112.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectPoolBounded())
                .build();
    }
}
