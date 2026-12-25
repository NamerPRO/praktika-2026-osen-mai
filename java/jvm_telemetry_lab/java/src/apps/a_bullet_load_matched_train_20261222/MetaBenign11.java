package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign11 {
    private MetaBenign11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_11", "benign", "metaspace_benign")
                .description("Metaspace benign FixedPluginRegistry: фиксированный пул плагинов: конечное число классов на фиксированном числе ClassLoader; проектная ёмкость ~24 MiB (оценка 24.0 MiB, 5468 ед. загрузки); профиль delayed; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~24.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_fixed_plugin_registry_plateau: limit~24MiB (delayed)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("FixedPluginRegistry: фиксированный пул плагинов: конечное число классов на фиксированном числе ClassLoader.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:FixedPluginRegistry+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220061L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "FixedPluginRegistry")
                .param("mechanism", "MetaBenignMechanisms.FixedPluginRegistry")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.56)
                .param("extra_alloc_mibps_est", 0.02)
                .param("churn_target_mibps", 2.24)
                .param("churnBytes", 48934)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 5468)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 720451)
                .param("maxPerTick", 12)
                .param("windowSec", 360.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 180.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("loadersCount", 12)
                .profile(GrowthProfile.constant())
                .load(48.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.FixedPluginRegistry())
                .build();
    }
}
