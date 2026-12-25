package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class MetaLeak06 {
    private MetaLeak06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_METASPACE_LEAK_06", "leak", "metaspace_leak")
                .description("Metaspace leak MethodHandleClassLeak: сгенерированные классы + MethodHandle на статический метод удерживаются; генерируется и удерживается 3946 классов (оценка +16.0 MiB Metaspace за 1800 с); профиль пилообразная скорость при монотонном накоплении; страта low.")
                .expected("Metaspace used растёт примерно на 16.0 MiB за 1800 с; загруженные классы и удерживающие их структуры (сгенерированные классы + MethodHandle на статический метод удерживаются) не выгружаются; heap ограничен churn и транзиентной генерацией.")
                .expectedGrowthPattern("metaspace_sawtooth_cumulative: +3946classes/+16.0MiB_over_1800s (MethodHandleClassLeak)")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("Ожидается сигнал metaspace-домена: рост Metaspace/class space и ClassLoad без ClassUnload; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MethodHandleClassLeak: сгенерированные классы + MethodHandle на статический метод удерживаются; сильные ссылки на Class/ClassLoader/Proxy/MethodHandle не позволяют выгрузить классы.")
                .classificationRationale("Классы определены и удерживаются долгоживущими сильными ссылками; выгрузка невозможна, число классов и потребление Metaspace растут без ограничения.")
                .leakTypes("metaspace_retention,methodhandle_class_retention")
                .combination("class_generation:MethodHandleClassLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220081L)
                .param("load_band", "low")
                .param("domain", "metaspace")
                .param("label", "leak")
                .param("variant", "MethodHandleClassLeak")
                .param("mechanism", "MetaLeakMechanisms.MethodHandleClassLeak")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.6)
                .param("extra_alloc_mibps_est", 0.01333)
                .param("churn_target_mibps", 1.28667)
                .param("churnBytes", 26983)
                .param("target_mean_rps", 50.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 3946)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 520)
                .param("fieldsPerClass", 3)
                .param("padStrings", 14)
                .param("padStringLen", 56)
                .param("shapeSeed", 710222)
                .param("maxPerTick", 12)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 450.0)
                .param("tranches", 6)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(40.8071, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new MetaLeakMechanisms.MethodHandleClassLeak())
                .build();
    }
}
