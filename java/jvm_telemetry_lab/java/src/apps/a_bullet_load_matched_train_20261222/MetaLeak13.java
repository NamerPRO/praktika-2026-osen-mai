package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak13 {
    private MetaLeak13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_13", "leak", "metaspace_leak")
                .description("Metaspace leak AppLoaderClassLeak: классы определяются в app ClassLoader через Lookup.defineClass и удерживаются; генерируется и удерживается 3666 классов (оценка +10.0 MiB Metaspace за 1800 с); профиль пилообразная скорость при монотонном накоплении; страта medium.")
                .expected("Metaspace used растёт примерно на 10.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (классы определяются в app ClassLoader через Lookup.defineClass и удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_sawtooth_cumulative: +3666classes/+10.0MiB_over_1800s (AppLoaderClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("AppLoaderClassLeak: классы определяются в app ClassLoader через Lookup.defineClass и удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,app_loader_class_growth")
                .combination("class_generation:AppLoaderClassLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220088L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "AppLoaderClassLeak")
                .param("mechanism", "MetaLeakMechanisms.AppLoaderClassLeak")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.00833)
                .param("churn_target_mibps", 2.19167)
                .param("churnBytes", 38302)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3666)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 710481)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 600.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.AppLoaderClassLeak())
                .build();
    }
}
