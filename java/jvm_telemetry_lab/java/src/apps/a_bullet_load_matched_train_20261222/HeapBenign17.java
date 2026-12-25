package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign17 {
    private HeapBenign17() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_17", "benign", "heap_benign")
                .description("Heap benign BoundedSessionLru: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_session_lru_fill_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedSessionLru: LRU-кэш сессий с вытеснением самой старой сессии при переполнении.")
                .classificationRationale("Ёмкость/время удержания ограничены (maxSessions=24576, сессия=2×1024B; keySpace=24576, после заполнения почти все запросы — попадания (минимум old-gen мусора)); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedSessionLru+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220017L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedSessionLru")
                .param("mechanism", "HeapBenignMechanisms.BoundedSessionLru")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.66)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 3.33333)
                .param("churnBytes", 72818)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 48.0)
                .param("maxSessions", 24576)
                .param("attrsPerSession", 2)
                .param("attrBytes", 1024)
                .param("keySpace", 24576)
                .profile(GrowthProfile.periodic(0.2, 600.0))
                .load(48.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedSessionLru())
                .build();
    }
}
