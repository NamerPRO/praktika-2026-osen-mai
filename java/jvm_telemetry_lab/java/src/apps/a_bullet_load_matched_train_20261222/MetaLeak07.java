package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak07 {
    private MetaLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_07", "leak", "metaspace_leak")
                .description("Metaspace leak ReflectiveClassLeak: сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются; генерируется и удерживается 5924 классов (оценка +26.0 MiB Metaspace за 1800 с); профиль опережающий в начале, продолжающийся до конца; страта low.")
                .expected("Metaspace used растёт примерно на 26.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_front_loaded: +5924classes/+26.0MiB_over_1800s (ReflectiveClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ReflectiveClassLeak: сгенерированные классы + кэш getDeclaredMethods/Fields удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,reflection_metadata_growth")
                .combination("class_generation:ReflectiveClassLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220082L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ReflectiveClassLeak")
                .param("mechanism", "MetaLeakMechanisms.ReflectiveClassLeak")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.68)
                .param("extra_alloc_mibps_est", 0.02167)
                .param("churn_target_mibps", 1.35833)
                .param("churnBytes", 25897)
                .param("target_mean_rps", 55.0)
                .param("profile_mean_factor", 1.23067)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 5924)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 710259)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "front_loaded")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.rampThenPlateau(1200.0, 1.25, 0.0))
                .load(44.6912, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ReflectiveClassLeak())
                .build();
    }
}
