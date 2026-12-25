package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign05 {
    private MetaBenign05() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_05", "benign", "metaspace_benign")
                .description("Metaspace benign HiddenClassWarmup: ограниченный набор hidden-классов, определяемый до лимита, затем переиспользование; проектная ёмкость ~10 MiB (оценка 10.0 MiB, 5046 ед. загрузки); профиль delayed; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~10.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_hidden_warmup_plateau: limit~10MiB (delayed)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("HiddenClassWarmup: ограниченный набор hidden-классов, определяемый до лимита, затем переиспользование.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:HiddenClassWarmup+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220055L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "HiddenClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.HiddenClassWarmup")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.66)
                .param("extra_alloc_mibps_est", 0.00833)
                .param("churn_target_mibps", 1.35167)
                .param("churnBytes", 31496)
                .param("target_mean_rps", 45.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 5046)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 720205)
                .param("maxPerTick", 16)
                .param("windowSec", 300.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 120.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0012, 300.0))
                .load(45.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.HiddenClassWarmup())
                .build();
    }
}
