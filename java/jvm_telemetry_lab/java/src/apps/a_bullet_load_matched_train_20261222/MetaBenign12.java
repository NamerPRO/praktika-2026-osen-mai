package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign12 {
    private MetaBenign12() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_12", "benign", "metaspace_benign")
                .description("Metaspace benign BoundedProxyRegistry: ограниченный реестр динамических прокси: генерация до лимита, затем переиспользование; проектная ёмкость ~10 MiB (оценка 10.0 MiB, 1942 ед. загрузки); профиль linear; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~10.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_bounded_proxy_registry_plateau: limit~10MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("BoundedProxyRegistry: ограниченный реестр динамических прокси: генерация до лимита, затем переиспользование.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:BoundedProxyRegistry+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220062L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "BoundedProxyRegistry")
                .param("mechanism", "MetaBenignMechanisms.BoundedProxyRegistry")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.00833)
                .param("churn_target_mibps", 1.99167)
                .param("churnBytes", 38674)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 1942)
                .param("shapeSeed", 720492)
                .param("maxPerTick", 8)
                .param("shapeScale", 1)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.BoundedProxyRegistry())
                .build();
    }
}
