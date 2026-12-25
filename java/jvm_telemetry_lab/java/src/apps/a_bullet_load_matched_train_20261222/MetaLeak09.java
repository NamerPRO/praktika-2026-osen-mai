package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak09 {
    private MetaLeak09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_09", "leak", "metaspace_leak")
                .description("Metaspace leak LoaderWithInstancesLeak: батчевый ClassLoader + экземпляры классов удерживаются; генерируется и удерживается 4715 классов (оценка +30.0 MiB Metaspace за 1800 с); профиль линейный (равномерный); страта medium.")
                .expected("Metaspace used растёт примерно на 30.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (батчевый ClassLoader + экземпляры классов удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_linear: +4715classes/+30.0MiB_over_1800s (LoaderWithInstancesLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("LoaderWithInstancesLeak: батчевый ClassLoader + экземпляры классов удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classloader_instance_leak")
                .combination("class_generation:LoaderWithInstancesLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220084L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "LoaderWithInstancesLeak")
                .param("mechanism", "MetaLeakMechanisms.LoaderWithInstancesLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.025)
                .param("churn_target_mibps", 2.015)
                .param("churnBytes", 58691)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4715)
                .param("methodsPerClass", 4)
                .param("nopsPerMethod", 420)
                .param("fieldsPerClass", 6)
                .param("padStrings", 26)
                .param("padStringLen", 48)
                .param("shapeSeed", 710333)
                .param("maxPerTick", 10)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.LoaderWithInstancesLeak())
                .build();
    }
}
