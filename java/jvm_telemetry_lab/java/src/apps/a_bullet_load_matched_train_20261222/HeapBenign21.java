package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign21 {
    private HeapBenign21() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_21", "benign", "heap_benign")
                .description("Heap benign StartupSlabWarmup: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_slab_warmup_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("StartupSlabWarmup: слэбы по 256 KiB, набираемые за 300 с до 48 MiB, далее только чтение/касание.")
                .classificationRationale("Ёмкость/время удержания ограничены (slabMiB=48, slabBytes=256KiB (не humongous); после заполнения новые слэбы не выделяются); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:StartupSlabWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220021L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "StartupSlabWarmup")
                .param("mechanism", "HeapBenignMechanisms.StartupSlabWarmup")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 3.57333)
                .param("churnBytes", 46836)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("slabMiB", 48.0)
                .param("slabBytes", 262144)
                .param("slabSizeMiB", 0.25)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.StartupSlabWarmup())
                .build();
    }
}
