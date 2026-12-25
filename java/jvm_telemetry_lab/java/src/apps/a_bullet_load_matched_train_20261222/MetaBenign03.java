package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign03 {
    private MetaBenign03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_03", "benign", "metaspace_benign")
                .description("Metaspace benign FixedPluginRegistry: фиксированный пул плагинов: конечное число классов на фиксированном числе ClassLoader; проектная ёмкость ~18 MiB (оценка 18.0 MiB, 2829 ед. загрузки); профиль linear; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~18.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_fixed_plugin_registry_plateau: limit~18MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("FixedPluginRegistry: фиксированный пул плагинов: конечное число классов на фиксированном числе ClassLoader.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:FixedPluginRegistry+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220053L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "FixedPluginRegistry")
                .param("mechanism", "MetaBenignMechanisms.FixedPluginRegistry")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.015)
                .param("churn_target_mibps", 1.385)
                .param("churnBytes", 40341)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2829)
                .param("methodsPerClass", 4)
                .param("nopsPerMethod", 420)
                .param("fieldsPerClass", 6)
                .param("padStrings", 26)
                .param("padStringLen", 48)
                .param("shapeSeed", 720123)
                .param("maxPerTick", 12)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("loadersCount", 8)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.FixedPluginRegistry())
                .build();
    }
}
