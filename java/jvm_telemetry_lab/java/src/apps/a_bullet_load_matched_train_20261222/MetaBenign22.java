package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign22 {
    private MetaBenign22() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_22", "benign", "metaspace_benign")
                .description("Metaspace benign ReflectionMetadataWarmup: ограниченный прогрев классов с кэшированием reflection-метаданных; проектная ёмкость ~12 MiB (оценка 12.0 MiB, 4400 ед. загрузки); профиль linear; страта high.")
                .expected("Metaspace растёт до проектной ёмкости (~12.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_reflection_warmup_plateau: limit~12MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("ReflectionMetadataWarmup: ограниченный прогрев классов с кэшированием reflection-метаданных.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:ReflectionMetadataWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220072L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "ReflectionMetadataWarmup")
                .param("mechanism", "MetaBenignMechanisms.ReflectionMetadataWarmup")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.74)
                .param("extra_alloc_mibps_est", 0.01)
                .param("churn_target_mibps", 3.43)
                .param("churnBytes", 40871)
                .param("target_mean_rps", 88.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4400)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 720902)
                .param("maxPerTick", 16)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(88.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.ReflectionMetadataWarmup())
                .build();
    }
}
