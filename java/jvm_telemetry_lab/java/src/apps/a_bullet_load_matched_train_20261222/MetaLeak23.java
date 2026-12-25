package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak23 {
    private MetaLeak23() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_23", "leak", "metaspace_leak")
                .description("Metaspace leak ReflectiveClassLeak: сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются; генерируется и удерживается 3300 классов (оценка +9.0 MiB Metaspace за 1800 с); профиль пачками (bursty); страта high.")
                .expected("Metaspace used растёт примерно на 9.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_bursty: +3300classes/+9.0MiB_over_1800s (ReflectiveClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ReflectiveClassLeak: сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,reflection_metadata_growth")
                .combination("class_generation:ReflectiveClassLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220098L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ReflectiveClassLeak")
                .param("mechanism", "MetaLeakMechanisms.ReflectiveClassLeak")
                .param("load_profile", "accelerated")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.04)
                .param("extra_alloc_mibps_est", 0.0075)
                .param("churn_target_mibps", 3.7325)
                .param("churnBytes", 40769)
                .param("target_mean_rps", 96.0)
                .param("profile_mean_factor", 1.39274)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3300)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 710851)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 45.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.accelerated(0.0004, 1.4))
                .load(68.9288, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ReflectiveClassLeak())
                .build();
    }
}
