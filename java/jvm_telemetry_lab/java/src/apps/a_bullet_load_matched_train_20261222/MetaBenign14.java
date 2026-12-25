package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign14 {
    private MetaBenign14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_14", "benign", "metaspace_benign")
                .description("Metaspace benign ReflectionMetadataWarmup: ограниченный прогрев классов с кэшированием reflection-метаданных; проектная ёмкость ~8 MiB (оценка 8.0 MiB, 4037 ед. загрузки); профиль stepwise; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~8.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_reflection_warmup_plateau: limit~8MiB (stepwise)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("ReflectionMetadataWarmup: ограниченный прогрев классов с кэшированием reflection-метаданных.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:ReflectionMetadataWarmup+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220064L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "ReflectionMetadataWarmup")
                .param("mechanism", "MetaBenignMechanisms.ReflectionMetadataWarmup")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.4)
                .param("extra_alloc_mibps_est", 0.00667)
                .param("churn_target_mibps", 2.09333)
                .param("churnBytes", 33258)
                .param("target_mean_rps", 66.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4037)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 720574)
                .param("maxPerTick", 16)
                .param("windowSec", 300.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 4)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(53.8653, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.ReflectionMetadataWarmup())
                .build();
    }
}
