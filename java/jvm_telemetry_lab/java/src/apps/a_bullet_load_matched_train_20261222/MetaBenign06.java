package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign06 {
    private MetaBenign06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_06", "benign", "metaspace_benign")
                .description("Metaspace benign ReflectionMetadataWarmup: ограниченный прогрев классов с кэшированием reflection-метаданных; проектная ёмкость ~20 MiB (оценка 20.0 MiB, 4557 ед. загрузки); профиль linear; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~20.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_reflection_warmup_plateau: limit~20MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("ReflectionMetadataWarmup: ограниченный прогрев классов с кэшированием reflection-метаданных.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:ReflectionMetadataWarmup+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220056L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "ReflectionMetadataWarmup")
                .param("mechanism", "MetaBenignMechanisms.ReflectionMetadataWarmup")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.6)
                .param("extra_alloc_mibps_est", 0.01667)
                .param("churn_target_mibps", 1.28333)
                .param("churnBytes", 26913)
                .param("target_mean_rps", 50.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4557)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 720246)
                .param("maxPerTick", 12)
                .param("windowSec", 360.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(40.8071, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.ReflectionMetadataWarmup())
                .build();
    }
}
