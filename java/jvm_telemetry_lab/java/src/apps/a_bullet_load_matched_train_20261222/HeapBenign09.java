package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign09 {
    private HeapBenign09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_09", "benign", "heap_benign")
                .description("Heap benign BatchBufferClear: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_batch_accumulate_then_clear_sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BatchBufferClear: батч из 24576 элементов по 1 KiB, очищаемый при достижении лимита (backpressure-буфер).")
                .classificationRationale("Ёмкость/время удержания ограничены (batchItems=24576 × itemBytes=1024; при заполнении список очищается (clear)); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BatchBufferClear+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220009L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BatchBufferClear")
                .param("mechanism", "HeapBenignMechanisms.BatchBufferClear")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.03516)
                .param("churn_target_mibps", 2.00484)
                .param("churnBytes", 58395)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("itemBytes", 1024)
                .param("batchItems", 24576)
                .param("plateauMiB", 24.0)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BatchBufferClear())
                .build();
    }
}
