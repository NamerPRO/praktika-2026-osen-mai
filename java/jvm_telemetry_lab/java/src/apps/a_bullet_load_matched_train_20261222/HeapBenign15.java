package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign15 {
    private HeapBenign15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_15", "benign", "heap_benign")
                .description("Heap benign IdempotencyTtlCache: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_idempotency_ttl_window_bounded")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("IdempotencyTtlCache: окно идемпотентности с TTL 600 с и жёстким maxEntries.")
                .classificationRationale("Ёмкость/время удержания ограничены (ttlSec=600, maxEntries=54000×512B; записи истекают и удаляются); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:IdempotencyTtlCache+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220015L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "IdempotencyTtlCache")
                .param("mechanism", "HeapBenignMechanisms.IdempotencyTtlCache")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.6)
                .param("extra_alloc_mibps_est", 0.03516)
                .param("churn_target_mibps", 2.26484)
                .param("churnBytes", 32984)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("valueBytes", 512)
                .param("ttlSec", 600.0)
                .param("maxEntries", 54000)
                .profile(GrowthProfile.constant())
                .load(72.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.IdempotencyTtlCache())
                .build();
    }
}
