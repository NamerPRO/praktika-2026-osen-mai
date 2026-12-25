package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign18 {
    private MetaBenign18() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_18", "benign", "metaspace_benign")
                .description("Metaspace benign StaggeredClassWarmup: медленный ограниченный прогрев батчами (несколько ClassLoader) с остановкой на проектной ёмкости; проектная ёмкость ~20 MiB (оценка 20.0 MiB, 7333 ед. загрузки); профиль linear; страта high.")
                .expected("Metaspace растёт до проектной ёмкости (~20.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_staggered_warmup_plateau: limit~20MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("StaggeredClassWarmup: медленный ограниченный прогрев батчами (несколько ClassLoader) с остановкой на проектной ёмкости.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:StaggeredClassWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220068L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "StaggeredClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.StaggeredClassWarmup")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.01667)
                .param("churn_target_mibps", 3.52333)
                .param("churnBytes", 65973)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 7333)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 720738)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("batchSize", 40)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.StaggeredClassWarmup())
                .build();
    }
}
