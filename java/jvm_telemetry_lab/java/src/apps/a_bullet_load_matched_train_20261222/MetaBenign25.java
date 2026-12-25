package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign25 {
    private MetaBenign25() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_25", "benign", "metaspace_benign")
                .description("Metaspace benign BoundedClassWarmup: ограниченный прогрев: генерация классов до фиксированного числа, затем только чтение/касание; проектная ёмкость ~8 MiB (оценка 8.0 MiB, 1823 ед. загрузки); профиль linear; страта high.")
                .expected("Metaspace растёт до проектной ёмкости (~8.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_bounded_warmup_plateau: limit~8MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("BoundedClassWarmup: ограниченный прогрев: генерация классов до фиксированного числа, затем только чтение/касание.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:BoundedClassWarmup+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220075L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "BoundedClassWarmup")
                .param("mechanism", "MetaBenignMechanisms.BoundedClassWarmup")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.86)
                .param("extra_alloc_mibps_est", 0.00667)
                .param("churn_target_mibps", 3.55333)
                .param("churnBytes", 33267)
                .param("target_mean_rps", 112.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 1823)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 721025)
                .param("maxPerTick", 16)
                .param("windowSec", 150.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(112.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.BoundedClassWarmup())
                .build();
    }
}
