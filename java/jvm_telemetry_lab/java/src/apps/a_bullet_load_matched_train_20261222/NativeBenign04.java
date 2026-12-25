package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign04 {
    private NativeBenign04() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_04", "benign", "native_benign")
                .description("Native benign DirectByteBudgetLru: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки low.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_direct_byte_budget_lru_evict_and_free")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectByteBudgetLru: LRU-кэш direct-буферов с бюджетом 36 MiB; вытесненные буферы освобождаются через Cleaner.")
                .classificationRationale("Объём offheap ограничен сверху (budgetMiB=36, chunkBytes=128KiB, keySpace=576; при превышении бюджета eldest освобождается); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectByteBudgetLru+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220104L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectByteBudgetLru")
                .param("mechanism", "NativeBenignMechanisms.DirectByteBudgetLru")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.56)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.26)
                .param("churnBytes", 33030)
                .param("target_mean_rps", 40.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("budgetMiB", 36.0)
                .param("chunkBytes", 131072)
                .param("keySpace", 576)
                .profile(GrowthProfile.constant())
                .load(40.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectByteBudgetLru())
                .build();
    }
}
