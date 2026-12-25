package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign14 {
    private HeapBenign14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_14", "benign", "heap_benign")
                .description("Heap benign BoundedMetricsRegistry: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_bounded_metrics_stable")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedMetricsRegistry: реестр метрик с фиксированной кардинальностью (массив счётчиков).")
                .classificationRationale("Ёмкость/время удержания ограничены (cardinality=128; фиксированный массив, аллокаций на запрос нет); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedMetricsRegistry+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220014L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedMetricsRegistry")
                .param("mechanism", "HeapBenignMechanisms.BoundedMetricsRegistry")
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
                .param("cardinality", 128)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(53.8653, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedMetricsRegistry())
                .build();
    }
}
