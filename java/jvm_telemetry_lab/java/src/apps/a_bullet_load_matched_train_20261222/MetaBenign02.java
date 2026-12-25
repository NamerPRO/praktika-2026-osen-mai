package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign02 {
    private MetaBenign02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_02", "benign", "metaspace_benign")
                .description("Metaspace benign StaggeredClassWarmup: медленный ограниченный прогрев батчами (несколько ClassLoader) с остановкой на проектной ёмкости; проектная ёмкость ~12 MiB (оценка 12.0 MiB, 2734 ед. загрузки); профиль linear; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~12.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_staggered_warmup_plateau: limit~12MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("StaggeredClassWarmup: медленный ограниченный прогрев батчами (несколько ClassLoader) с остановкой на проектной ёмкости.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:StaggeredClassWarmup+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220052L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "StaggeredClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.StaggeredClassWarmup")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.01)
                .param("churn_target_mibps", 1.33)
                .param("churnBytes", 43581)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2734)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 720082)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("batchSize", 32)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.StaggeredClassWarmup())
                .build();
    }
}
