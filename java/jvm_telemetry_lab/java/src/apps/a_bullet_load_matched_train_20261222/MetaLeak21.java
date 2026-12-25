package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak21 {
    private MetaLeak21() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_21", "leak", "metaspace_leak")
                .description("Metaspace leak ClassLoaderBatchLeak: новый URL-less ClassLoader на батч классов; loader и Class удерживаются; генерируется и удерживается 7291 классов (оценка +32.0 MiB Metaspace за 1800 с); профиль двухфазный; страта high.")
                .expected("Metaspace used растёт примерно на 32.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (новый URL-less ClassLoader на батч классов; loader и Class удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_two_phase: +7291classes/+32.0MiB_over_1800s (ClassLoaderBatchLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("ClassLoaderBatchLeak: новый URL-less ClassLoader на батч классов; loader и Class удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,classloader_leak,class_growth")
                .combination("class_generation:ClassLoaderBatchLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220096L)
                .param("load_band", "high")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "ClassLoaderBatchLeak")
                .param("mechanism", "MetaLeakMechanisms.ClassLoaderBatchLeak")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 3.57333)
                .param("churnBytes", 46836)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 7291)
                .param("methodsPerClass", 3)
                .param("nopsPerMethod", 320)
                .param("fieldsPerClass", 4)
                .param("padStrings", 18)
                .param("padStringLen", 40)
                .param("shapeSeed", 710777)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .param("batchSize", 12)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.ClassLoaderBatchLeak())
                .build();
    }
}
