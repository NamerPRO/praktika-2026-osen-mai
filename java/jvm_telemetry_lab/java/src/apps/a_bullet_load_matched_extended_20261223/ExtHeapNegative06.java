package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtHeapNegative06 {
    private ExtHeapNegative06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_HEAP_TRANSIENT_BOUNDED_NEGATIVE_06", "non_leak_transient", "HeapTransientBoundedNegative")
                .description("Heap negative non_leak_transient LongStackFrameTransient: каждый 64-й запрос создаёт локальный DTO 256 KiB на стековом фрейме, касается, держит 5 мс и отпускает; DTO не сохраняется в полях; страта medium.")
                .expected("Возможны короткие пики heapUsed на 256 KiB во время запроса, но после возврата DTO недостижим и собирается YoungGC; устойчивого роста heap нет; threadCount/metaspace/offheap стабильны.")
                .expectedGrowthPattern("transient_heap_spike_release_long_stack_frame (LongStackFrameTransient)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается отсутствие устойчивого роста: кратковременный пик/возврат heapUsed, после сбора нет наклона OldGen; метка 0 (non_leak_transient).")
                .retentionMechanism("LongStackFrameTransient: DTO живёт только в локальной переменной во время обработки запроса и освобождается сразу после выхода из onRequest; сильных ссылок нет.")
                .classificationRationale("Временное удержание на стеке ограничено временем запроса; после возврата объект недостижим — это не утечка.")
                .leakTypes("")
                .combination("transient_retention:LongStackFrameTransient+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230141L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "non_leak_transient")
                .param("variant", "LongStackFrameTransient")
                .param("mechanism", "ExtHeapNegativeMechanisms.LongStackFrameTransient")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.14062)
                .param("churn_target_mibps", 1.89938)
                .param("churnBytes", 55323)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("dtoKiB", 256)
                .param("everyNRequests", 64)
                .param("slowMs", 5.0)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtHeapNegativeMechanisms.LongStackFrameTransient())
                .build();
    }
}
