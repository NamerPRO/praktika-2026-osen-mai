package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign21 {
    private MetaBenign21() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_21", "benign", "metaspace_benign")
                .description("Metaspace benign HiddenClassWarmup: ограниченный набор hidden-классов, определяемый до лимита, затем переиспользование; проектная ёмкость ~18 MiB (оценка 18.0 MiB, 4439 ед. загрузки); профиль stepwise; страта high.")
                .expected("Metaspace растёт до проектной ёмкости (~18.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_hidden_warmup_plateau: limit~18MiB (stepwise)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("HiddenClassWarmup: ограниченный набор hidden-классов, определяемый до лимита, затем переиспользование.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:HiddenClassWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220071L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "HiddenClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.HiddenClassWarmup")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.015)
                .param("churn_target_mibps", 3.585)
                .param("churnBytes", 46989)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4439)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 520)
                .param("fieldsPerClass", 3)
                .param("padStrings", 14)
                .param("padStringLen", 56)
                .param("shapeSeed", 720861)
                .param("maxPerTick", 12)
                .param("windowSec", 300.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 5)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.HiddenClassWarmup())
                .build();
    }
}
