package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak19 {
    private MetaLeak19() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_19", "leak", "metaspace_leak")
                .description("Metaspace leak LoaderWithInstancesLeak: батчевый ClassLoader + экземпляры классов удерживаются; генерируется и удерживается 8074 классов (оценка +16.0 MiB Metaspace за 1800 с); профиль пачками (bursty); страта high.")
                .expected("Metaspace used растёт примерно на 16.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (батчевый ClassLoader + экземпляры классов удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_bursty: +8074classes/+16.0MiB_over_1800s (LoaderWithInstancesLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("LoaderWithInstancesLeak: батчевый ClassLoader + экземпляры классов удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classloader_instance_leak")
                .combination("class_generation:LoaderWithInstancesLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220094L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "LoaderWithInstancesLeak")
                .param("mechanism", "MetaLeakMechanisms.LoaderWithInstancesLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.01333)
                .param("churn_target_mibps", 3.68667)
                .param("churnBytes", 60402)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 8074)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 710703)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 450.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.LoaderWithInstancesLeak())
                .build();
    }
}
