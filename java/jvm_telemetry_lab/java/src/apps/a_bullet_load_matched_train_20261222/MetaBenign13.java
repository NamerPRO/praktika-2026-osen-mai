package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign13 {
    private MetaBenign13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_13", "benign", "metaspace_benign")
                .description("Metaspace benign HiddenClassWarmup: ограниченный набор hidden-классов, определяемый до лимита, затем переиспользование; проектная ёмкость ~6 MiB (оценка 6.0 MiB, 2200 ед. загрузки); профиль linear; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~6.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_hidden_warmup_plateau: limit~6MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("HiddenClassWarmup: ограниченный набор hidden-классов, определяемый до лимита, затем переиспользование.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:HiddenClassWarmup+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220063L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "HiddenClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.HiddenClassWarmup")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.005)
                .param("churn_target_mibps", 2.195)
                .param("churnBytes", 38360)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2200)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 720533)
                .param("maxPerTick", 16)
                .param("windowSec", 120.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.HiddenClassWarmup())
                .build();
    }
}
