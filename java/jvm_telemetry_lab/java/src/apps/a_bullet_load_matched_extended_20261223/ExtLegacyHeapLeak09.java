package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtLegacyHeapLeak09 {
    private ExtLegacyHeapLeak09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_LEGACY_HEAP_LEAK_EXTRA_09", "leak", "LegacyHeapLeakExtra")
                .description("Legacy heap leak ReferenceQueueBacklogAndAsyncQueueRetention (old228 ReferenceQueueBacklog + UnboundedAsyncQueue): paced-payload (~32 MiB) копится в очереди без потребителя, а ReferenceQueue не вычитывается и накапливает слабые ссылки; heap растёт; страта medium.")
                .expected("heapUsed/oldGen растут примерно на 32 MiB удерживаемых payload в LinkedBlockingQueue; ReferenceQueue/список weak-ссылок накапливают объекты; threadCount/metaspace/offheap стабильны.")
                .expectedGrowthPattern("heap_bursty:+32MiB_async_queue+reference_queue_backlog (ReferenceQueueBacklogAndAsyncQueueRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост heapUsed/oldGen, retention укажет элементы очереди/ReferenceQueue; threads/metaspace стабильны.")
                .retentionMechanism("ReferenceQueueBacklogAndAsyncQueueRetention: LinkedBlockingQueue без потребителя удерживает payload; ReferenceQueue не опрашивается, а список ссылок удерживает Reference-объекты.")
                .classificationRationale("Очередь задач и очередь ссылок не ограничены и не вычитываются; удерживаемые payload и метаданные ссылок растут до конца окна.")
                .leakTypes("heap_retention,unbounded_async_queue,reference_queue_backlog")
                .combination("single_retention_mechanism:ReferenceQueueBacklogAndAsyncQueueRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230069L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ReferenceQueueBacklogAndAsyncQueueRetention")
                .param("mechanism", "ExtLegacyHeapLeakMechanisms.ReferenceQueueBacklogAndAsyncQueueRetention")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.01956)
                .param("churn_target_mibps", 1.98044)
                .param("churnBytes", 38456)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 32.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 49152)
                .param("refsPerChunk", 2)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtLegacyHeapLeakMechanisms.ReferenceQueueBacklogAndAsyncQueueRetention())
                .build();
    }
}
