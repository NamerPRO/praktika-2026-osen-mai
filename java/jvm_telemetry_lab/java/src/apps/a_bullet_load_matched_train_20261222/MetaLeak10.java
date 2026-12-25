package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak10 {
    private MetaLeak10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_10", "leak", "metaspace_leak")
                .description("Metaspace leak HiddenNoInitClassLeak: hidden-классы без инициализации (initialize=false); Class удерживаются; генерируется и удерживается 6055 классов (оценка +12.0 MiB Metaspace за 1800 с); профиль с задержкой старта; страта medium.")
                .expected("Metaspace used растёт примерно на 12.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (hidden-классы без инициализации (initialize=false); Class удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_delayed: +6055classes/+12.0MiB_over_1800s (HiddenNoInitClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("HiddenNoInitClassLeak: hidden-классы без инициализации (initialize=false); Class удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,hidden_class_leak")
                .combination("class_generation:HiddenNoInitClassLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220085L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "HiddenNoInitClassLeak")
                .param("mechanism", "MetaLeakMechanisms.HiddenNoInitClassLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.01)
                .param("churn_target_mibps", 2.15)
                .param("churnBytes", 53677)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 6055)
                .param("methodsPerClass", 1)
                .param("nopsPerMethod", 160)
                .param("fieldsPerClass", 1)
                .param("padStrings", 8)
                .param("padStringLen", 24)
                .param("shapeSeed", 710370)
                .param("maxPerTick", 16)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 600.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.HiddenNoInitClassLeak())
                .build();
    }
}
