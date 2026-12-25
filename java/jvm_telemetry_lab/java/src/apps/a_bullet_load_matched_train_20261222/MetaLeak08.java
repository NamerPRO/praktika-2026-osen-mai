package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak08 {
    private MetaLeak08() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_08", "leak", "metaspace_leak")
                .description("Metaspace leak ClassValueClassLeak: сгенерированные классы + значения ClassValue удерживаются вместе с классами; генерируется и удерживается 7333 классов (оценка +20.0 MiB Metaspace за 1800 с); профиль двухфазный; страта low.")
                .expected("Metaspace used растёт примерно на 20.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + значения ClassValue удерживаются вместе с классами) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_two_phase: +7333classes/+20.0MiB_over_1800s (ClassValueClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ClassValueClassLeak: сгенерированные классы + значения ClassValue удерживаются вместе с классами; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classvalue_retention")
                .combination("class_generation:ClassValueClassLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220083L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ClassValueClassLeak")
                .param("mechanism", "MetaLeakMechanisms.ClassValueClassLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.62)
                .param("extra_alloc_mibps_est", 0.01667)
                .param("churn_target_mibps", 1.30333)
                .param("churnBytes", 22777)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 7333)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 710296)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(60.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ClassValueClassLeak())
                .build();
    }
}
