package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign04 {
    private MetaBenign04() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_04", "benign", "metaspace_benign")
                .description("Metaspace benign BoundedProxyRegistry: ограниченный реестр динамических прокси: генерация до лимита, затем переиспользование; проектная ёмкость ~8 MiB (оценка 8.0 MiB, 1553 ед. загрузки); профиль linear; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~8.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_bounded_proxy_registry_plateau: limit~8MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("BoundedProxyRegistry: ограниченный реестр динамических прокси: генерация до лимита, затем переиспользование.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:BoundedProxyRegistry+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220054L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "BoundedProxyRegistry")
                .param("mechanism", "MetaBenignMechanisms.BoundedProxyRegistry")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.56)
                .param("extra_alloc_mibps_est", 0.00666)
                .param("churn_target_mibps", 1.25334)
                .param("churnBytes", 32855)
                .param("target_mean_rps", 40.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 1553)
                .param("shapeSeed", 720164)
                .param("maxPerTick", 8)
                .param("shapeScale", 1)
                .param("windowSec", 240.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(40.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.BoundedProxyRegistry())
                .build();
    }
}
