package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign12 {
    private HeapBenign12() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_12", "benign", "heap_benign")
                .description("Heap benign WeakRefTracker: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_weak_reference_tracking_stable")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("WeakRefTracker: WeakReference-очередь с усечением до maxRefs; объекты собираются GC.")
                .classificationRationale("Ёмкость/время удержания ограничены (maxRefs=4096; при переполнении удаляется самый старый WeakReference); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:WeakRefTracker+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220012L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "WeakRefTracker")
                .param("mechanism", "HeapBenignMechanisms.WeakRefTracker")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.05273)
                .param("churn_target_mibps", 1.94727)
                .param("churnBytes", 37812)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("maxRefs", 4096)
                .param("valueBytes", 1024)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.WeakRefTracker())
                .build();
    }
}
