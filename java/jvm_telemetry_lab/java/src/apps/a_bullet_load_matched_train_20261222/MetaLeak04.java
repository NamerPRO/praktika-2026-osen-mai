package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak04 {
    private MetaLeak04() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_04", "leak", "metaspace_leak")
                .description("Metaspace leak AppLoaderClassLeak: классы определяются в app ClassLoader через Lookup.defineClass и удерживаются; генерируется и удерживается 3458 классов (оценка +22.0 MiB Metaspace за 1800 с); профиль пачками (bursty); страта low.")
                .expected("Metaspace used растёт примерно на 22.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (классы определяются в app ClassLoader через Lookup.defineClass и удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_bursty: +3458classes/+22.0MiB_over_1800s (AppLoaderClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("AppLoaderClassLeak: классы определяются в app ClassLoader через Lookup.defineClass и удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,app_loader_class_growth")
                .combination("class_generation:AppLoaderClassLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220079L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "AppLoaderClassLeak")
                .param("mechanism", "MetaLeakMechanisms.AppLoaderClassLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.56)
                .param("extra_alloc_mibps_est", 0.01834)
                .param("churn_target_mibps", 1.24166)
                .param("churnBytes", 32549)
                .param("target_mean_rps", 40.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3458)
                .param("methodsPerClass", 4)
                .param("nopsPerMethod", 420)
                .param("fieldsPerClass", 6)
                .param("padStrings", 26)
                .param("padStringLen", 48)
                .param("shapeSeed", 710148)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(40.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.AppLoaderClassLeak())
                .build();
    }
}
