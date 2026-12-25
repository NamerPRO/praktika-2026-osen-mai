package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign23 {
    private HeapBenign23() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_23", "benign", "heap_benign")
                .description("Heap benign BoundedExpiringRing: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_fifo_short_ttl_expiring_ring_steady_state")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("BoundedExpiringRing: FIFO-кольцо с коротким TTL 45 с и ограничением maxEntries (записи истекают до промоушена).")
                .classificationRationale("Ёмкость/время удержания ограничены (maxEntries=4968×1024B, ttlSec=45; просроченная голова удаляется в step, live-set ≈ rps×45×1KiB); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:BoundedExpiringRing+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220023L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "BoundedExpiringRing")
                .param("mechanism", "HeapBenignMechanisms.BoundedExpiringRing")
                .param("load_profile", "accelerated")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.04)
                .param("extra_alloc_mibps_est", 0.09375)
                .param("churn_target_mibps", 3.64625)
                .param("churnBytes", 39827)
                .param("target_mean_rps", 96.0)
                .param("profile_mean_factor", 1.39274)
                .param("load_window_offset_sec", 622.0)
                .param("maxEntries", 4968)
                .param("valueBytes", 1024)
                .param("ttlSec", 45.0)
                .profile(GrowthProfile.accelerated(0.0004, 1.4))
                .load(68.9288, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.BoundedExpiringRing())
                .build();
    }
}
