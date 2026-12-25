package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign11 {
    private HeapBenign11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_11", "benign", "heap_benign")
                .description("Heap benign SoftRefBoundedCache: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_bounded_softref_cache_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("SoftRefBoundedCache: кэш SoftReference с ограниченным keySpace/maxEntries и очисткой пустых ссылок.")
                .classificationRationale("Ёмкость/время удержания ограничены (maxEntries=20480 × 2048B (≤40 MiB), keySpace=20480; таблица ограничена, cleared refs удаляются); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:SoftRefBoundedCache+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220011L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "SoftRefBoundedCache")
                .param("mechanism", "HeapBenignMechanisms.SoftRefBoundedCache")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.56)
                .param("extra_alloc_mibps_est", 0.02222)
                .param("churn_target_mibps", 2.23778)
                .param("churnBytes", 48885)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 40.0)
                .param("valueBytes", 2048)
                .param("maxEntries", 20480)
                .param("keySpace", 20480)
                .profile(GrowthProfile.constant())
                .load(48.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.SoftRefBoundedCache())
                .build();
    }
}
