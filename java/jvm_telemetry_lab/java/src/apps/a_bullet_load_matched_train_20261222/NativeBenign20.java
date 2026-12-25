package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign20 {
    private NativeBenign20() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_20", "benign", "native_benign")
                .description("Native benign DirectByteBudgetLru: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки high.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_direct_byte_budget_lru_evict_and_free")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DirectByteBudgetLru: LRU-кэш direct-буферов с бюджетом 24 MiB и освобождением вытесненных буферов.")
                .classificationRationale("Объём offheap ограничен сверху (budgetMiB=24, chunkBytes=64KiB, keySpace=768; вытеснение eldest + Cleaner); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:DirectByteBudgetLru+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220120L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "DirectByteBudgetLru")
                .param("mechanism", "NativeBenignMechanisms.DirectByteBudgetLru")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.6)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.3)
                .param("churnBytes", 48060)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("budgetMiB", 24.0)
                .param("chunkBytes", 65536)
                .param("keySpace", 768)
                .profile(GrowthProfile.sawtooth(0.001, 450.0))
                .load(72.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.DirectByteBudgetLru())
                .build();
    }
}
