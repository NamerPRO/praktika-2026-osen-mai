package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak17 {
    private MetaLeak17() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_17", "leak", "metaspace_leak")
                .description("Metaspace leak MethodHandleClassLeak: сгенерированные классы + MethodHandle на статический метод удерживаются; генерируется и удерживается 8799 классов (оценка +24.0 MiB Metaspace за 1800 с); профиль с задержкой старта; страта high.")
                .expected("Metaspace used растёт примерно на 24.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + MethodHandle на статический метод удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_delayed: +8799classes/+24.0MiB_over_1800s (MethodHandleClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MethodHandleClassLeak: сгенерированные классы + MethodHandle на статический метод удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,methodhandle_class_retention")
                .combination("class_generation:MethodHandleClassLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220092L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "MethodHandleClassLeak")
                .param("mechanism", "MetaLeakMechanisms.MethodHandleClassLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.66)
                .param("extra_alloc_mibps_est", 0.02)
                .param("churn_target_mibps", 3.34)
                .param("churnBytes", 72963)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 8799)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 710629)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 450.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 600.0))
                .load(48.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.MethodHandleClassLeak())
                .build();
    }
}
