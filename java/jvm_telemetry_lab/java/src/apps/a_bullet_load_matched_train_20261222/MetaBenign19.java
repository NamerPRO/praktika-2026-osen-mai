package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign19 {
    private MetaBenign19() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_19", "benign", "metaspace_benign")
                .description("Metaspace benign FixedPluginRegistry: фиксированный пул плагинов: конечное число классов на фиксированном числе ClassLoader; проектная ёмкость ~4 MiB (оценка 4.0 MiB, 2018 ед. загрузки); профиль linear; страта high.")
                .expected("Metaspace растёт до проектной ёмкости (~4.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_fixed_plugin_registry_plateau: limit~4MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("FixedPluginRegistry: фиксированный пул плагинов: конечное число классов на фиксированном числе ClassLoader.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:FixedPluginRegistry+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220069L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "FixedPluginRegistry")
                .param("mechanism", "MetaBenignMechanisms.FixedPluginRegistry")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.00333)
                .param("churn_target_mibps", 3.69667)
                .param("churnBytes", 60566)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2018)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 720779)
                .param("maxPerTick", 16)
                .param("windowSec", 120.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("loadersCount", 4)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.FixedPluginRegistry())
                .build();
    }
}
