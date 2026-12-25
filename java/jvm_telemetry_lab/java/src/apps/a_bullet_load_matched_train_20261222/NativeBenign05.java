package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign05 {
    private NativeBenign05() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_05", "benign", "native_benign")
                .description("Native benign DirectBorrowReturnPool: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки low.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_borrow_return_direct_pool_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectBorrowReturnPool: пул direct-буферов 32 MiB с выдачей и гарантированным возвратом на каждом запросе.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=32, chunkMiB=1; borrow/return, ёмкость ограничена); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectBorrowReturnPool+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220105L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectBorrowReturnPool")
                .param("mechanism", "NativeBenignMechanisms.DirectBorrowReturnPool")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.66)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.36)
                .param("churnBytes", 31690)
                .param("target_mean_rps", 45.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 32.0)
                .param("chunkMiB", 1)
                .param("windowSec", 180.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0012, 300.0))
                .load(45.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectBorrowReturnPool())
                .build();
    }
}
