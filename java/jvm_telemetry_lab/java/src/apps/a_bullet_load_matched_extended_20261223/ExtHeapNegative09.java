package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtHeapNegative09 {
    private ExtHeapNegative09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_HEAP_TRANSIENT_BOUNDED_NEGATIVE_09", "non_leak_bounded", "HeapTransientBoundedNegative")
                .description("Heap negative non_leak_bounded ThreadLocalReusedBounded: каждый App-воркер один раз создаёт ThreadLocal-буфер 128 KiB и переиспользует его in-place без новых аллокаций; число записей ограничено числом воркеров (base_conc); страта medium.")
                .expected("heap растёт один раз на ≤base_conc×128 KiB (≤768 KiB суммарно) и выходит на плато; повторных аллокаций нет; threadCount/metaspace/offheap стабильны.")
                .expectedGrowthPattern("bounded_threadlocal_reuse_plateau (ThreadLocalReusedBounded)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается отсутствие устойчивого роста: небольшой разовый прогрев ThreadLocal и плато; метка 0 (non_leak_bounded).")
                .retentionMechanism("ThreadLocalReusedBounded: ThreadLocal<byte[]> инициализируется один раз на поток и переиспользуется (in-place touch); размер фиксирован contextKiB, новые массивы не создаются.")
                .classificationRationale("Объём ограничен числом потоков и фиксированным размером буфера; удержание не растёт — не утечка.")
                .leakTypes("")
                .combination("bounded_threadlocal:ThreadLocalReusedBounded+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230144L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "non_leak_bounded")
                .param("variant", "ThreadLocalReusedBounded")
                .param("mechanism", "ExtHeapNegativeMechanisms.ThreadLocalReusedBounded")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.00021)
                .param("churn_target_mibps", 1.99979)
                .param("churnBytes", 38832)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("contextKiB", 128)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtHeapNegativeMechanisms.ThreadLocalReusedBounded())
                .build();
    }
}
