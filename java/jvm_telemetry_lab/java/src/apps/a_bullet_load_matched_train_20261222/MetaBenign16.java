package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaBenign16 {
    private MetaBenign16() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_BENIGN_16", "benign", "metaspace_benign")
                .description("Metaspace benign MethodHandleWarmup: ограниченный прогрев классов и MethodHandle-ов до фиксированного лимита; проектная ёмкость ~22 MiB (оценка 22.0 MiB, 3458 ед. загрузки); профиль delayed; страта medium.")
                .expected("Metaspace растёт до проектной ёмкости (~22.0 MiB) и выходит на плато; после достижения лимита новые классы не определяются; heap ограничен churn.")
                .expectedGrowthPattern("benign_metaspace_methodhandle_warmup_plateau: limit~22MiB (delayed)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Устойчивого неограниченного роста Metaspace не ожидается: выход на плато/остановка загрузки; metaspace-канал должен оставаться benign.")
                .retentionMechanism("MethodHandleWarmup: ограниченный прогрев классов и MethodHandle-ов до фиксированного лимита.")
                .classificationRationale("Число загружаемых классов ограничено проектным пределом; после прогрева загрузка прекращается, Metaspace стабилизируется на плато (без неограниченного удержания).")
                .leakTypes("")
                .combination("bounded_class_loading:MethodHandleWarmup+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220066L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "benign")
                .param("variant", "MethodHandleWarmup")
                .param("mechanism", "MetaBenignMechanisms.MethodHandleWarmup")
                .param("load_profile", "linear")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.36)
                .param("extra_alloc_mibps_est", 0.01834)
                .param("churn_target_mibps", 2.04166)
                .param("churnBytes", 27447)
                .param("target_mean_rps", 78.0)
                .param("profile_mean_factor", 1.18264)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3458)
                .param("methodsPerClass", 4)
                .param("nopsPerMethod", 420)
                .param("fieldsPerClass", 6)
                .param("padStrings", 26)
                .param("padStringLen", 48)
                .param("shapeSeed", 720656)
                .param("maxPerTick", 12)
                .param("windowSec", 360.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 120.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.linear(0.00012))
                .load(65.9541, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaBenignMechanisms.MethodHandleWarmup())
                .build();
    }
}
