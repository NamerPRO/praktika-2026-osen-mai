package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign24 {
    private MetaBenign24() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_24", "benign", "metaspace_benign")
                .description("Metaspace benign MethodHandleWarmup: ограниченный прогрев классов и MethodHandle-ов до фиксированного лимита; проектная ёмкость ~5 MiB (оценка 5.0 MiB, 2523 ед. загрузки); профиль linear; страта high.")
                .expected("Metaspace растёт до проектной ёмкости (~5.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_methodhandle_warmup_plateau: limit~5MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("MethodHandleWarmup: ограниченный прогрев классов и MethodHandle-ов до фиксированного лимита.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:MethodHandleWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220074L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "MethodHandleWarmup")
                .param("mechanism", "MetaBenignMechanisms.MethodHandleWarmup")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.7)
                .param("extra_alloc_mibps_est", 0.00417)
                .param("churn_target_mibps", 3.39583)
                .param("churnBytes", 34238)
                .param("target_mean_rps", 104.0)
                .param("profile_mean_factor", 1.0686)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2523)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 720984)
                .param("maxPerTick", 16)
                .param("windowSec", 180.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.015, 300.0))
                .load(97.3236, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.MethodHandleWarmup())
                .build();
    }
}
