package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapLeak06 {
    private ExtOffheapLeak06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_LEAK_06", "leak", "OffheapLeak")
                .description("Offheap leak DirectByteBufferListLeak: ByteBuffer.allocateDirect чанками 512 KiB–1 MiB с касанием страниц и удержанием в списке без освобождения; целевой net-рост ~28 MiB за 1800 с; страта medium.")
                .expected("directCount/directMemoryMiB и directCapacityMiB (BufferPoolMXBean) растут примерно на 28 MiB и сохраняются до конца окна; heap/метаspace стабильны; threadCount стабилен.")
                .expectedGrowthPattern("offheap_linear:+28MiB_direct_over_1800s (DirectByteBufferListLeak)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Ожидается сигнал offheap-домена: устойчивый рост directMemoryMiB/directCapacityMiB и container/RSS при стабильных heap и metaspace; threadCount стабилен.")
                .retentionMechanism("DirectByteBufferListLeak: прямые буферы достижимы из списка механизма; страницы затронуты, Cleaner не вызывается, буферы не вытесняются.")
                .classificationRationale("Вне-кучная память удерживается сильными ссылками и монотонно растёт без ограничения; освобождение не происходит до конца окна.")
                .leakTypes("native_retention,direct_buffer_leak,offheap_retention")
                .combination("single_retention_mechanism:DirectByteBufferListLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230021L)
                .param("load_band", "medium")
                .param("domain", "offheap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "DirectByteBufferListLeak")
                .param("mechanism", "ExtOffheapLeakMechanisms.DirectByteBufferListLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.04)
                .param("churnBytes", 59419)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 28.0)
                .param("chunkMinBytes", 524288)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapLeakMechanisms.DirectByteBufferListLeak())
                .build();
    }
}
