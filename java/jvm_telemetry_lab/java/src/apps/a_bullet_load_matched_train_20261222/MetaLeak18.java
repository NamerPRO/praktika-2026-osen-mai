package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak18 {
    private MetaLeak18() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_18", "leak", "metaspace_leak")
                .description("Metaspace leak ClassValueClassLeak: сгенерированные классы + значения ClassValue удерживаются вместе с классами; генерируется и удерживается 7891 классов (оценка +32.0 MiB Metaspace за 1800 с); профиль линейный (равномерный); страта high.")
                .expected("Metaspace used растёт примерно на 32.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + значения ClassValue удерживаются вместе с классами) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_linear: +7891classes/+32.0MiB_over_1800s (ClassValueClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ClassValueClassLeak: сгенерированные классы + значения ClassValue удерживаются вместе с классами; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classvalue_retention")
                .combination("class_generation:ClassValueClassLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220093L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ClassValueClassLeak")
                .param("mechanism", "MetaLeakMechanisms.ClassValueClassLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 3.51333)
                .param("churnBytes", 65786)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 7891)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 520)
                .param("fieldsPerClass", 3)
                .param("padStrings", 14)
                .param("padStringLen", 56)
                .param("shapeSeed", 710666)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ClassValueClassLeak())
                .build();
    }
}
