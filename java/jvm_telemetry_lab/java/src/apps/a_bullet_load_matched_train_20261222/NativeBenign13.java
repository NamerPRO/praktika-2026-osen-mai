package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign13 {
    private NativeBenign13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_13", "benign", "native_benign")
                .description("Native benign DirectBorrowReturnPool: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки medium.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_borrow_return_direct_pool_stepwise_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectBorrowReturnPool: пул direct-буферов 40 MiB, набираемый ступенями за 240 с, с выдачей/возвратом.")
                .classificationRationale("Объём offheap ограничен сверху (targetMiB=40, chunkMiB=2; borrow/return, ёмкость фиксирована); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectBorrowReturnPool+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220113L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectBorrowReturnPool")
                .param("mechanism", "NativeBenignMechanisms.DirectBorrowReturnPool")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.2)
                .param("churnBytes", 38448)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 40.0)
                .param("chunkMiB", 2)
                .param("windowSec", 240.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 4)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectBorrowReturnPool())
                .build();
    }
}
