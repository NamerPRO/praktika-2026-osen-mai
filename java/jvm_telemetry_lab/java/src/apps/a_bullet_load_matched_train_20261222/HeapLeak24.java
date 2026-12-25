package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak24 {
    private HeapLeak24() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_24", "leak", "heap_leak")
                .description("Heap leak ByteBufferHeapCacheLeak: удержание данных через кэш heap ByteBuffer без вытеснения; рост с задержкой старта задержкой 900 с; целевой net retention ~42 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (кэш heap ByteBuffer без вытеснения); суммарный net retention ориентировочно 42 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_delayed: net_growth~42MiB_over_1800s (ByteBufferHeapCacheLeak)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ByteBufferHeapCacheLeak: кэш heap ByteBuffer без вытеснения; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,heap_buffer_cache")
                .combination("single_retention_mechanism:ByteBufferHeapCacheLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220049L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ByteBufferHeapCacheLeak")
                .param("mechanism", "HeapLeakMechanisms.ByteBufferHeapCacheLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.7)
                .param("extra_alloc_mibps_est", 0.0252)
                .param("churn_target_mibps", 3.3748)
                .param("churnBytes", 34026)
                .param("target_mean_rps", 104.0)
                .param("profile_mean_factor", 1.0686)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 42.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 900.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.015, 300.0))
                .load(97.3236, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ByteBufferHeapCacheLeak())
                .build();
    }
}
