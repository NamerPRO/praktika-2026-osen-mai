package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak16 {
    private MetaLeak16() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_16", "leak", "metaspace_leak")
                .description("Metaspace leak HiddenClassLeak: hidden-классы через Lookup.defineHiddenClass(initialize=true); Class удерживаются; генерируется и удерживается 5343 классов (оценка +34.0 MiB Metaspace за 1800 с); профиль опережающий в начале, продолжающийся до конца; страта medium.")
                .expected("Metaspace used растёт примерно на 34.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (hidden-классы через Lookup.defineHiddenClass(initialize=true); Class удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_front_loaded: +5343classes/+34.0MiB_over_1800s (HiddenClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("HiddenClassLeak: hidden-классы через Lookup.defineHiddenClass(initialize=true); Class удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,hidden_class_leak")
                .combination("class_generation:HiddenClassLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220091L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "HiddenClassLeak")
                .param("mechanism", "MetaLeakMechanisms.HiddenClassLeak")
                .param("load_profile", "linear")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.36)
                .param("extra_alloc_mibps_est", 0.02833)
                .param("churn_target_mibps", 2.03167)
                .param("churnBytes", 27312)
                .param("target_mean_rps", 78.0)
                .param("profile_mean_factor", 1.18264)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 5343)
                .param("methodsPerClass", 4)
                .param("nopsPerMethod", 420)
                .param("fieldsPerClass", 6)
                .param("padStrings", 26)
                .param("padStringLen", 48)
                .param("shapeSeed", 710592)
                .param("maxPerTick", 10)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "front_loaded")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.linear(0.00012))
                .load(65.9541, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.HiddenClassLeak())
                .build();
    }
}
