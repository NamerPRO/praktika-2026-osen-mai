package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign10 {
    private MetaBenign10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_10", "benign", "metaspace_benign")
                .description("Metaspace benign StaggeredClassWarmup: медленный ограниченный прогрев батчами (несколько ClassLoader) с остановкой на проектной ёмкости; проектная ёмкость ~10 MiB (оценка 10.0 MiB, 2466 ед. загрузки); профиль linear; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~10.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_staggered_warmup_plateau: limit~10MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("StaggeredClassWarmup: медленный ограниченный прогрев батчами (несколько ClassLoader) с остановкой на проектной ёмкости.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:StaggeredClassWarmup+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220060L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "StaggeredClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.StaggeredClassWarmup")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.00833)
                .param("churn_target_mibps", 2.15167)
                .param("churnBytes", 53719)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2466)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 520)
                .param("fieldsPerClass", 3)
                .param("padStrings", 14)
                .param("padStringLen", 56)
                .param("shapeSeed", 720410)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("batchSize", 24)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.StaggeredClassWarmup())
                .build();
    }
}
