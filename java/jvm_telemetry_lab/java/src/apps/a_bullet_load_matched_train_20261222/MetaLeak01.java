package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak01 {
    private MetaLeak01() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_01", "leak", "metaspace_leak")
                .description("Metaspace leak ClassLoaderBatchLeak: новый URL-less ClassLoader на батч классов; loader и Class удерживаются; генерируется и удерживается 5133 классов (оценка +14.0 MiB Metaspace за 1800 с); профиль линейный (равномерный); страта low.")
                .expected("Metaspace used растёт примерно на 14.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (новый URL-less ClassLoader на батч классов; loader и Class удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_linear: +5133classes/+14.0MiB_over_1800s (ClassLoaderBatchLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ClassLoaderBatchLeak: новый URL-less ClassLoader на батч классов; loader и Class удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classloader_leak,class_growth")
                .combination("class_generation:ClassLoaderBatchLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220076L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ClassLoaderBatchLeak")
                .param("mechanism", "MetaLeakMechanisms.ClassLoaderBatchLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.58)
                .param("extra_alloc_mibps_est", 0.01167)
                .param("churn_target_mibps", 1.26833)
                .param("churnBytes", 47498)
                .param("target_mean_rps", 28.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 5133)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 220)
                .param("fieldsPerClass", 2)
                .param("padStrings", 10)
                .param("padStringLen", 32)
                .param("shapeSeed", 710037)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("batchSize", 8)
                .profile(GrowthProfile.constant())
                .load(28.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ClassLoaderBatchLeak())
                .build();
    }
}
