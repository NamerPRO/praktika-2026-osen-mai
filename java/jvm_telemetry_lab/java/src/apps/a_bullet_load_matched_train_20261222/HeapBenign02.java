package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign02 {
    private HeapBenign02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_02", "benign", "heap_benign")
                .description("Heap benign BoundedFifoRing: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_bounded_fifo_ring_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedFifoRing: кольцевой FIFO-буфер на ArrayDeque с вытеснением головы при переполнении.")
                .classificationRationale("Ёмкость/время удержания ограничены (maxEntries=12288, valueBytes=2048; при size>maxEntries удаляется первый элемент); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedFifoRing+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220002L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedFifoRing")
                .param("mechanism", "HeapBenignMechanisms.BoundedFifoRing")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.0625)
                .param("churn_target_mibps", 1.2775)
                .param("churnBytes", 41861)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 24.0)
                .param("maxEntries", 12288)
                .param("valueBytes", 2048)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedFifoRing())
                .build();
    }
}
