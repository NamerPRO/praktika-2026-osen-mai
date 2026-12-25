package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak15 {
    private MetaLeak15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_15", "leak", "metaspace_leak")
                .description("Metaspace leak ReflectiveClassLeak: сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются; генерируется и удерживается 4541 классов (оценка +9.0 MiB Metaspace за 1800 с); профиль двухфазный; страта medium.")
                .expected("Metaspace used растёт примерно на 9.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_two_phase: +4541classes/+9.0MiB_over_1800s (ReflectiveClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ReflectiveClassLeak: сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,reflection_metadata_growth")
                .combination("class_generation:ReflectiveClassLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220090L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ReflectiveClassLeak")
                .param("mechanism", "MetaLeakMechanisms.ReflectiveClassLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.6)
                .param("extra_alloc_mibps_est", 0.0075)
                .param("churn_target_mibps", 2.2925)
                .param("churnBytes", 33387)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4541)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 710555)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(72.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ReflectiveClassLeak())
                .build();
    }
}
