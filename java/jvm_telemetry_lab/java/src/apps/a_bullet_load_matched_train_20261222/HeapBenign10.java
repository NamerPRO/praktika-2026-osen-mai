package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign10 {
    private HeapBenign10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_10", "benign", "heap_benign")
                .description("Heap benign StreamingChunkProcessor: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_stable_transient_streaming_chunks")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("StreamingChunkProcessor: поточная обработка: 2 чанка по 1 KiB на запрос, чанки умирают молодыми.")
                .classificationRationale("Ёмкость/время удержания ограничены (chunksPerRequest=2, chunkKiB=1; ссылки не удерживаются, live-set постоянный); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:StreamingChunkProcessor+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220010L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "StreamingChunkProcessor")
                .param("mechanism", "HeapBenignMechanisms.StreamingChunkProcessor")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.08203)
                .param("churn_target_mibps", 2.07797)
                .param("churnBytes", 51879)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("chunksPerRequest", 2)
                .param("chunkKiB", 1)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.StreamingChunkProcessor())
                .build();
    }
}
