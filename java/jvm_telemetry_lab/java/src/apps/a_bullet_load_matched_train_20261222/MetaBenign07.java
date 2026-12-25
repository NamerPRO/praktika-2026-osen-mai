package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign07 {
    private MetaBenign07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_07", "benign", "metaspace_benign")
                .description("Metaspace benign ClassValueScratch: фиксированный набор классов с ClassValue-кэшем; число классов ограничено; проектная ёмкость ~14 MiB (оценка 14.0 MiB, 3453 ед. загрузки); профиль stepwise; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~14.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_classvalue_bounded_plateau: limit~14MiB (stepwise)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("ClassValueScratch: фиксированный набор классов с ClassValue-кэшем; число классов ограничено.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:ClassValueScratch+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220057L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "ClassValueScratch")
                .param("mechanism", "MetaBenignMechanisms.ClassValueScratch")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.68)
                .param("extra_alloc_mibps_est", 0.01167)
                .param("churn_target_mibps", 1.36833)
                .param("churnBytes", 26087)
                .param("target_mean_rps", 55.0)
                .param("profile_mean_factor", 1.23067)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3453)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 520)
                .param("fieldsPerClass", 3)
                .param("padStrings", 14)
                .param("padStringLen", 56)
                .param("shapeSeed", 720287)
                .param("maxPerTick", 16)
                .param("windowSec", 240.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 4)
                .profile(GrowthProfile.rampThenPlateau(1200.0, 1.25, 0.0))
                .load(44.6912, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.ClassValueScratch())
                .build();
    }
}
