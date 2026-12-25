package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign09 {
    private MetaBenign09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_09", "benign", "metaspace_benign")
                .description("Metaspace benign BoundedClassWarmup: ограниченный прогрев: генерация классов до фиксированного числа, затем только чтение/касание; проектная ёмкость ~14 MiB (оценка 14.0 MiB, 7065 ед. загрузки); профиль bursty; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~14.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_bounded_warmup_plateau: limit~14MiB (bursty)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("BoundedClassWarmup: ограниченный прогрев: генерация классов до фиксированного числа, затем только чтение/касание.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:BoundedClassWarmup+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220059L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "BoundedClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.BoundedClassWarmup")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.01167)
                .param("churn_target_mibps", 2.02833)
                .param("churnBytes", 59079)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 7065)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 720369)
                .param("maxPerTick", 16)
                .param("windowSec", 420.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.BoundedClassWarmup())
                .build();
    }
}
