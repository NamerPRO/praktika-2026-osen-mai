package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign06 {
    private HeapBenign06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_06", "benign", "heap_benign")
                .description("Heap benign DelayedWarmupPlateau: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_delayed_warmup_fill_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("DelayedWarmupPlateau: отложенный прогрев: 300 с без роста, затем заполнение до 45 MiB за 360 с и плато.")
                .classificationRationale("Ёмкость/время удержания ограничены (plateauMiB=45, maxEntries=5760×8192B; после достижения ёмкости рост прекращается); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:DelayedWarmupPlateau+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220006L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "DelayedWarmupPlateau")
                .param("mechanism", "HeapBenignMechanisms.DelayedWarmupPlateau")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.6)
                .param("extra_alloc_mibps_est", 0.025)
                .param("churn_target_mibps", 1.275)
                .param("churnBytes", 26739)
                .param("target_mean_rps", 50.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("plateauMiB", 45.0)
                .param("valueBytes", 8192)
                .param("maxEntries", 5760)
                .param("windowSec", 660.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(40.8071, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.DelayedWarmupPlateau())
                .build();
    }
}
