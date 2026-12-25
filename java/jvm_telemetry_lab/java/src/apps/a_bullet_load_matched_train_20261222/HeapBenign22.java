package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign22 {
    private HeapBenign22() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_22", "benign", "heap_benign")
                .description("Heap benign BatchAggregationFlush: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_periodic_batch_aggregate_flush_sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BatchAggregationFlush: агрегация 30 MiB за цикл 450 с с очисткой на границе цикла (4 цикла).")
                .classificationRationale("Ёмкость/время удержания ограничены (batchMiB=30, cycleSec=450; в начале каждого цикла список очищается); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BatchAggregationFlush+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220022L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BatchAggregationFlush")
                .param("mechanism", "HeapBenignMechanisms.BatchAggregationFlush")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.74)
                .param("extra_alloc_mibps_est", 0.06667)
                .param("churn_target_mibps", 3.37333)
                .param("churnBytes", 40195)
                .param("target_mean_rps", 88.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("batchMiB", 30.0)
                .param("cycleSec", 450.0)
                .param("chunkBytes", 4096)
                .profile(GrowthProfile.constant())
                .load(88.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BatchAggregationFlush())
                .build();
    }
}
