package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak25 {
    private MetaLeak25() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_25", "leak", "metaspace_leak")
                .description("Metaspace leak MethodHandleClassLeak: сгенерированные классы + MethodHandle на статический метод удерживаются; генерируется и удерживается 4086 классов (оценка +26.0 MiB Metaspace за 1800 с); профиль с задержкой старта; страта high.")
                .expected("Metaspace used растёт примерно на 26.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + MethodHandle на статический метод удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_delayed: +4086classes/+26.0MiB_over_1800s (MethodHandleClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MethodHandleClassLeak: сгенерированные классы + MethodHandle на статический метод удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,methodhandle_class_retention")
                .combination("class_generation:MethodHandleClassLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220100L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "MethodHandleClassLeak")
                .param("mechanism", "MetaLeakMechanisms.MethodHandleClassLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.86)
                .param("extra_alloc_mibps_est", 0.02167)
                .param("churn_target_mibps", 3.53833)
                .param("churnBytes", 33127)
                .param("target_mean_rps", 112.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4086)
                .param("methodsPerClass", 4)
                .param("nopsPerMethod", 420)
                .param("fieldsPerClass", 6)
                .param("padStrings", 26)
                .param("padStringLen", 48)
                .param("shapeSeed", 710925)
                .param("maxPerTick", 10)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(112.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.MethodHandleClassLeak())
                .build();
    }
}
