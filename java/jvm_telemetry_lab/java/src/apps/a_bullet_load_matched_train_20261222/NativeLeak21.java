package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak21 {
    private NativeLeak21() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_21", "leak", "native_leak")
                .description("Native leak DirectPoolCheckoutLeak: пул прямых буферов: выданные буферы не возвращаются; целевой рост ~24 MiB offheap за 1800 с; профиль с задержкой старта; драйвер step; страта high.")
                .expected("Direct/mapped memory растёт примерно на 24 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_delayed: +24MiB_offheap_over_1800s (DirectPoolCheckoutLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectPoolCheckoutLeak: пул прямых буферов: выданные буферы не возвращаются; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,pool_checkout_leak")
                .combination("offheap_retention:DirectPoolCheckoutLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220146L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectPoolCheckoutLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectPoolCheckoutLeak")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.6)
                .param("churnBytes", 47186)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 24.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 600.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectPoolCheckoutLeak())
                .build();
    }
}
