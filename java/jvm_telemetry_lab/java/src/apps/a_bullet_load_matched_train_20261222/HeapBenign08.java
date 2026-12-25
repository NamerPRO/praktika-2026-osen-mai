package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign08 {
    private HeapBenign08() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_08", "benign", "heap_benign")
                .description("Heap benign WorkingSetAlternating: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_alternating_working_set_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("WorkingSetAlternating: знакопеременный рабочий набор 24 MiB: 450 с удержание, 450 с освобождение; 2 цикла.")
                .classificationRationale("Ёмкость/время удержания ограничены (workingMiB=24, holdSec=450, releaseSec=450, chunkBytes=128KiB (не humongous); память возвращается к базовому уровню каждый цикл); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:WorkingSetAlternating+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220008L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "WorkingSetAlternating")
                .param("mechanism", "HeapBenignMechanisms.WorkingSetAlternating")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.62)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 1.29333)
                .param("churnBytes", 22603)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("workingMiB", 24.0)
                .param("holdSec", 450.0)
                .param("releaseSec", 450.0)
                .param("periodSec", 900.0)
                .param("chunkBytes", 131072)
                .profile(GrowthProfile.constant())
                .load(60.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.WorkingSetAlternating())
                .build();
    }
}
