package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign09 {
    private NativeBenign09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_09", "benign", "native_benign")
                .description("Native benign DirectPoolBounded: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки medium.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_delayed_direct_pool_fill_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectPoolBounded: пул direct-буферов 28 MiB с задержкой 60 с и заполнением за 120 с, затем переиспользование.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=28, chunkMiB=1; ёмкость фиксирована, после заполнения только reuse); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectPoolBounded+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220109L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectPoolBounded")
                .param("mechanism", "NativeBenignMechanisms.DirectPoolBounded")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.04)
                .param("churnBytes", 59419)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 28.0)
                .param("chunkMiB", 1)
                .param("windowSec", 180.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 60.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectPoolBounded())
                .build();
    }
}
