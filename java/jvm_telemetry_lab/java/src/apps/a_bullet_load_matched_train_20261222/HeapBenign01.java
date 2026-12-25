package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign01 {
    private HeapBenign01() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_01", "benign", "heap_benign")
                .description("Heap benign BoundedLruCache: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_bounded_lru_fill_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedLruCache: LRU-кэш на LinkedHashMap(accessOrder=true) с removeEldestEntry(size()>maxEntries).")
                .classificationRationale("Ёмкость/время удержания ограничены (maxEntries=24576, valueBytes=2048, keySpace=98304; вытесняется самая старая запись); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedLruCache+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220001L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedLruCache")
                .param("mechanism", "HeapBenignMechanisms.BoundedLruCache")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.58)
                .param("extra_alloc_mibps_est", 0.04102)
                .param("churn_target_mibps", 1.23898)
                .param("churnBytes", 46399)
                .param("target_mean_rps", 28.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 48.0)
                .param("maxEntries", 24576)
                .param("valueBytes", 2048)
                .param("keySpace", 98304)
                .profile(GrowthProfile.constant())
                .load(28.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedLruCache())
                .build();
    }
}
