package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtHeapNegative15 {
    private ExtHeapNegative15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_HEAP_TRANSIENT_BOUNDED_NEGATIVE_15", "non_leak_bounded", "HeapTransientBoundedNegative")
                .description("Heap negative non_leak_bounded ThreadLocalVirtualThreadsBounded: фиксированные 64 виртуальных потока держат ThreadLocal-схему 64 KiB (4 MiB, создано на старте), а на каждый запрос эфемерный виртуальный поток с ThreadLocal 2 KiB завершается и освобождает схему; страта high.")
                .expected("Фиксированное потребление ~4 MiB (создано до окна наблюдения), эфемерные схемы 2 KiB короткоживущие; threadCount/platform threads ограничен (carrier-пул ForkJoinPool десятки потоков + фиксированные virtual threads, без монотонного роста); виртуальные потоки завершаются; устойчивого роста heap нет.")
                .expectedGrowthPattern("bounded_fixed_virtual_threads+ephemeral_finish (ThreadLocalVirtualThreadsBounded)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается отсутствие устойчивого роста: плато по фиксированным потокам и ограниченный carrier-пул, эфемерные потоки завершаются, threadCount не растёт монотонно; метка 0 (non_leak_bounded).")
                .retentionMechanism("ThreadLocalVirtualThreadsBounded: число фиксированных виртуальных потоков и их схем ограничено константой; эфемерные потоки живут микросекунды и завершаются вместе с ThreadLocal-значением.")
                .classificationRationale("Объём ограничен фиксированным числом потоков и размером схемы; эфемерные потоки не удерживаются — не утечка.")
                .leakTypes("")
                .combination("bounded_threadlocal_virtual_threads:ThreadLocalVirtualThreadsBounded+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230150L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "non_leak_bounded")
                .param("variant", "ThreadLocalVirtualThreadsBounded")
                .param("mechanism", "ExtHeapNegativeMechanisms.ThreadLocalVirtualThreadsBounded")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.3125)
                .param("churn_target_mibps", 3.2875)
                .param("churnBytes", 43090)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("fixedVirtualThreads", 64)
                .param("fixedSchemaKiB", 64)
                .param("ephemeralSchemaKiB", 2)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtHeapNegativeMechanisms.ThreadLocalVirtualThreadsBounded())
                .build();
    }
}
