package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak02 {
    private MetaLeak02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_02", "leak", "metaspace_leak")
                .description("Metaspace leak HiddenClassLeak: hidden-классы через Lookup.defineHiddenClass(initialize=true); Class удерживаются; генерируется и удерживается 4101 классов (оценка +18.0 MiB Metaspace за 1800 с); профиль с задержкой старта; страта low.")
                .expected("Metaspace used растёт примерно на 18.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (hidden-классы через Lookup.defineHiddenClass(initialize=true); Class удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_delayed: +4101classes/+18.0MiB_over_1800s (HiddenClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("HiddenClassLeak: hidden-классы через Lookup.defineHiddenClass(initialize=true); Class удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,hidden_class_leak")
                .combination("class_generation:HiddenClassLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220077L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "HiddenClassLeak")
                .param("mechanism", "MetaLeakMechanisms.HiddenClassLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.015)
                .param("churn_target_mibps", 1.325)
                .param("churnBytes", 43418)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4101)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 710074)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.HiddenClassLeak())
                .build();
    }
}
