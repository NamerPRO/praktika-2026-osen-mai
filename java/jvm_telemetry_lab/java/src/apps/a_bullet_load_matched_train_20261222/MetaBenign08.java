package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign08 {
    private MetaBenign08() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_08", "benign", "metaspace_benign")
                .description("Metaspace benign MethodHandleWarmup: ограниченный прогрев классов и MethodHandle-ов до фиксированного лимита; проектная ёмкость ~12 MiB (оценка 12.0 MiB, 4400 ед. загрузки); профиль linear; страта low.")
                .expected("Metaspace растёт до проектной ёмкости (~12.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_methodhandle_warmup_plateau: limit~12MiB (linear)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("MethodHandleWarmup: ограниченный прогрев классов и MethodHandle-ов до фиксированного лимита.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:MethodHandleWarmup+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220058L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "MethodHandleWarmup")
                .param("mechanism", "MetaBenignMechanisms.MethodHandleWarmup")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.62)
                .param("extra_alloc_mibps_est", 0.01)
                .param("churn_target_mibps", 1.31)
                .param("churnBytes", 22894)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4400)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 720328)
                .param("maxPerTick", 16)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(60.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.MethodHandleWarmup())
                .build();
    }
}
