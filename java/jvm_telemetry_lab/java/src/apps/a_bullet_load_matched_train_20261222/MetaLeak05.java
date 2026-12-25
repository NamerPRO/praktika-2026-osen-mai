package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak05 {
    private MetaLeak05() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_05", "leak", "metaspace_leak")
                .description("Metaspace leak DynamicProxyLeak: уникальные интерфейсы + сгенерированные java.lang.reflect.Proxy классы удерживаются; генерируется и удерживается 4660 классов (оценка +12.0 MiB Metaspace за 1800 с); профиль линейный (равномерный); страта low.")
                .expected("Metaspace used растёт примерно на 12.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (уникальные интерфейсы + сгенерированные java.lang.reflect.Proxy классы удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_linear: +4660classes/+12.0MiB_over_1800s (DynamicProxyLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DynamicProxyLeak: уникальные интерфейсы + сгенерированные java.lang.reflect.Proxy классы удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,dynamic_proxy_class_growth")
                .combination("class_generation:DynamicProxyLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220080L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "DynamicProxyLeak")
                .param("mechanism", "MetaLeakMechanisms.DynamicProxyLeak")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.66)
                .param("extra_alloc_mibps_est", 0.01)
                .param("churn_target_mibps", 1.35)
                .param("churnBytes", 31457)
                .param("target_mean_rps", 45.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 2330)
                .param("shapeSeed", 710185)
                .param("maxPerTick", 10)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0012, 300.0))
                .load(45.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.DynamicProxyLeak())
                .build();
    }
}
