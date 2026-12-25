package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak10 {
    private NativeLeak10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_10", "leak", "native_leak")
                .description("Native leak DirectPoolCheckoutLeak: пул прямых буферов: выданные буферы не возвращаются; целевой рост ~40 MiB offheap за 1800 с; профиль с задержкой старта; драйвер step; страта medium.")
                .expected("Direct/mapped memory растёт примерно на 40 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_delayed: +40MiB_offheap_over_1800s (DirectPoolCheckoutLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectPoolCheckoutLeak: пул прямых буферов: выданные буферы не возвращаются; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,pool_checkout_leak")
                .combination("offheap_retention:DirectPoolCheckoutLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220135L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectPoolCheckoutLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectPoolCheckoutLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.16)
                .param("churnBytes", 53927)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 40.0)
                .param("chunkMinBytes", 524288)
                .param("chunkMaxBytes", 524288)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 450.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectPoolCheckoutLeak())
                .build();
    }
}
