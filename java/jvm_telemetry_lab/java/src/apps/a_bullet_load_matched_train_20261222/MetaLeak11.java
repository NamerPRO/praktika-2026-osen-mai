package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak11 {
    private MetaLeak11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_11", "leak", "metaspace_leak")
                .description("Metaspace leak ClassLoaderBatchLeak: новый URL-less ClassLoader на батч классов; loader и Class удерживаются; генерируется и удерживается 6905 классов (оценка +28.0 MiB Metaspace за 1800 с); профиль пачками (bursty); страта medium.")
                .expected("Metaspace used растёт примерно на 28.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (новый URL-less ClassLoader на батч классов; loader и Class удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_bursty: +6905classes/+28.0MiB_over_1800s (ClassLoaderBatchLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ClassLoaderBatchLeak: новый URL-less ClassLoader на батч классов; loader и Class удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classloader_leak,class_growth")
                .combination("class_generation:ClassLoaderBatchLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220086L)
                .param("load_band", "medium")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ClassLoaderBatchLeak")
                .param("mechanism", "MetaLeakMechanisms.ClassLoaderBatchLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.56)
                .param("extra_alloc_mibps_est", 0.02333)
                .param("churn_target_mibps", 2.23667)
                .param("churnBytes", 48861)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 6905)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 520)
                .param("fieldsPerClass", 3)
                .param("padStrings", 14)
                .param("padStringLen", 56)
                .param("shapeSeed", 710407)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 45.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("batchSize", 12)
                .profile(GrowthProfile.constant())
                .load(48.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ClassLoaderBatchLeak())
                .build();
    }
}
