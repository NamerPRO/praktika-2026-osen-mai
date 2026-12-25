package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign04 {
    private HeapBenign04() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_04", "benign", "heap_benign")
                .description("Heap benign BoundedTtlCache: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_ttl_cache_fill_then_steady_state")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedTtlCache: TTL-кэш с истечением записей и жёстким потолком maxEntries.")
                .classificationRationale("Ёмкость/время удержания ограничены (ttlSec=450, ожидаемый plateau≈17.6 MiB, maxEntries=23400; просроченные записи удаляются в step); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedTtlCache+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220004L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedTtlCache")
                .param("mechanism", "HeapBenignMechanisms.BoundedTtlCache")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.56)
                .param("extra_alloc_mibps_est", 0.03906)
                .param("churn_target_mibps", 1.22094)
                .param("churnBytes", 32006)
                .param("target_mean_rps", 40.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 17.578)
                .param("valueBytes", 1024)
                .param("ttlSec", 450.0)
                .param("maxEntries", 23400)
                .profile(GrowthProfile.constant())
                .load(40.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedTtlCache())
                .build();
    }
}
