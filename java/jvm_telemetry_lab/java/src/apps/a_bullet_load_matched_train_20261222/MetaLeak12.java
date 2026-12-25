package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak12 {
    private MetaLeak12() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_12", "leak", "metaspace_leak")
                .description("Metaspace leak DynamicProxyLeak: уникальные интерфейсы + сгенерированные java.lang.reflect.Proxy классы удерживаются; генерируется и удерживается 7768 классов (оценка +20.0 MiB Metaspace за 1800 с); профиль ступенчатый (stepwise); страта medium.")
                .expected("Metaspace used растёт примерно на 20.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (уникальные интерфейсы + сгенерированные java.lang.reflect.Proxy классы удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_stepwise: +7768classes/+20.0MiB_over_1800s (DynamicProxyLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DynamicProxyLeak: уникальные интерфейсы + сгенерированные java.lang.reflect.Proxy классы удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,dynamic_proxy_class_growth")
                .combination("class_generation:DynamicProxyLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220087L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "DynamicProxyLeak")
                .param("mechanism", "MetaLeakMechanisms.DynamicProxyLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.01667)
                .param("churn_target_mibps", 1.98333)
                .param("churnBytes", 38512)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3884)
                .param("shapeSeed", 710444)
                .param("maxPerTick", 10)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.DynamicProxyLeak())
                .build();
    }
}
