package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign18 {
    private HeapBenign18() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_18", "benign", "heap_benign")
                .description("Heap benign ObjectGraphEphemeral: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_ephemeral_object_graph_stable")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("ObjectGraphEphemeral: временное дерево из 16 узлов с массивами по 96 B на запрос; граф недостижим после обработки.")
                .classificationRationale("Ёмкость/время удержания ограничены (nodes=16, nodeBytes=96; граф локален для запроса, не сохраняется); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:ObjectGraphEphemeral+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220018L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "ObjectGraphEphemeral")
                .param("mechanism", "HeapBenignMechanisms.ObjectGraphEphemeral")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.11621)
                .param("churn_target_mibps", 3.42379)
                .param("churnBytes", 64109)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("nodes", 16)
                .param("nodeBytes", 96)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.ObjectGraphEphemeral())
                .build();
    }
}
