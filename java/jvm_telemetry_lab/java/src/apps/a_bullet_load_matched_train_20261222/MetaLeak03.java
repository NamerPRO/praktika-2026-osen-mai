package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak03 {
    private MetaLeak03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_03", "leak", "metaspace_leak")
                .description("Metaspace leak PerClassLoaderLeak: отдельный ClassLoader на каждый сгенерированный класс; оба удерживаются; генерируется и удерживается 4541 классов (оценка +9.0 MiB Metaspace за 1800 с); профиль ступенчатый (stepwise); страта low.")
                .expected("Metaspace used растёт примерно на 9.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (отдельный ClassLoader на каждый сгенерированный класс; оба удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_stepwise: +4541classes/+9.0MiB_over_1800s (PerClassLoaderLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("PerClassLoaderLeak: отдельный ClassLoader на каждый сгенерированный класс; оба удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classloader_leak")
                .combination("class_generation:PerClassLoaderLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220078L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "PerClassLoaderLeak")
                .param("mechanism", "MetaLeakMechanisms.PerClassLoaderLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.0075)
                .param("churn_target_mibps", 1.3925)
                .param("churnBytes", 40560)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4541)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 710111)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.PerClassLoaderLeak())
                .build();
    }
}
