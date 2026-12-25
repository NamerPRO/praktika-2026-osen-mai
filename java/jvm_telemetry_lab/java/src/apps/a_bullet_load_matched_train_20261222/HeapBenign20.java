package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign20 {
    private HeapBenign20() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_20", "benign", "heap_benign")
                .description("Heap benign BoundedPriorityQueue: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_bounded_priority_queue_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedPriorityQueue: PriorityQueue с вытеснением минимального элемента при size>maxEntries.")
                .classificationRationale("Ёмкость/время удержания ограничены (maxEntries=12288 × 2048B; при переполнении poll() перед offer()); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedPriorityQueue+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220020L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedPriorityQueue")
                .param("mechanism", "HeapBenignMechanisms.BoundedPriorityQueue")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.6)
                .param("extra_alloc_mibps_est", 0.14062)
                .param("churn_target_mibps", 3.15938)
                .param("churnBytes", 46012)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 24.0)
                .param("maxEntries", 12288)
                .param("valueBytes", 2048)
                .profile(GrowthProfile.sawtooth(0.001, 450.0))
                .load(72.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedPriorityQueue())
                .build();
    }
}
