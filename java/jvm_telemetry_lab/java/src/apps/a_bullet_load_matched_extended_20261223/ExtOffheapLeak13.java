package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapLeak13 {
    private ExtOffheapLeak13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_LEAK_13", "leak", "OffheapLeak")
                .description("Offheap leak DirectPoolCheckoutLeak: пул прямых буферов выдаёт блоки по 1 MiB на запросы, но выданные блоки не возвращаются в пул и удерживаются списком; рост ~32 MiB ступенями; страта high.")
                .expected("directMemoryMiB/directCapacityMiB растут ступенчато до ~32 MiB; число checkouts растёт; heap, metaspace и threadCount стабильны.")
                .expectedGrowthPattern("offheap_stepwise:+32MiB_direct_over_1800s (DirectPoolCheckoutLeak)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Ожидается сигнал offheap-домена: ступенчатый рост directMemoryMiB/directCapacityMiB; heap/metaspace/threads стабильны.")
                .retentionMechanism("DirectPoolCheckoutLeak: выданные пулом прямые буферы остаются в списке outstanding; возврат в пул не выполняется, Cleaner не вызывается.")
                .classificationRationale("Каждый checkout без возврата увеличивает удерживаемую offheap-память; ограничения на объём выданных буферов нет.")
                .leakTypes("native_retention,direct_pool_checkout_leak,offheap_retention")
                .combination("single_retention_mechanism:DirectPoolCheckoutLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230028L)
                .param("load_band", "high")
                .param("domain", "offheap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "DirectPoolCheckoutLeak")
                .param("mechanism", "ExtOffheapLeakMechanisms.DirectPoolCheckoutLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.7)
                .param("churnBytes", 60621)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 32.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapLeakMechanisms.DirectPoolCheckoutLeak())
                .build();
    }
}
