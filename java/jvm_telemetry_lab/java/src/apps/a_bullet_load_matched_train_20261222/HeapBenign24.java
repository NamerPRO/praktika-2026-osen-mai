package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign24 {
    private HeapBenign24() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_24", "benign", "heap_benign")
                .description("Heap benign ByteBudgetLruCache: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_byte_budget_fill_then_bounded_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("ByteBudgetLruCache: LRU-кэш с байтовым бюджетом 48 MiB: при достижении бюджета новые ключи отклоняются (back-pressure), существующие перечитываются и обновляют порядок доступа.")
                .classificationRationale("Ёмкость/время удержания ограничены (budgetMiB=48, valueBytes=2048, keySpace=73728; суммарный объём значений ≤48 MiB, вытеснения после заполнения не выполняются (steady-state без аллокаций)); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:ByteBudgetLruCache+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220024L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "ByteBudgetLruCache")
                .param("mechanism", "HeapBenignMechanisms.ByteBudgetLruCache")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.7)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 3.37333)
                .param("churnBytes", 34012)
                .param("target_mean_rps", 104.0)
                .param("profile_mean_factor", 1.0686)
                .param("load_window_offset_sec", 622.0)
                .param("budgetMiB", 48.0)
                .param("valueBytes", 2048)
                .param("maxEntries", 24576)
                .param("keySpace", 73728)
                .profile(GrowthProfile.step(0.015, 300.0))
                .load(97.3236, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.ByteBudgetLruCache())
                .build();
    }
}
