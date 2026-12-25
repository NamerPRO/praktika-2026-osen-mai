package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsHeapLeak06 {
    private ExtThreadsHeapLeak06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_HEAP_LEAK_06", "leak", "ThreadsHeapLeak")
                .description("Threads+heap leak ExecutorQueueGrowthLeak: каждый 420-й запрос создаёт пул из 2 daemon-потоков, заблокированных навсегда, а paced-задачи с payload (цель ~36 MiB) копятся в очереди без потребителя; страта medium.")
                .expected("heap растёт до ~36 MiB удерживаемых payload-задач в очереди; threadCount/daemonThreadCount/startedThreadCount растут на ~240–690 потоков; потоки в WAITING; offheap/metaspace стабильны.")
                .expectedGrowthPattern("heap_linear:+36MiB_queued_tasks+thread_count_growth (ExecutorQueueGrowthLeak)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Ожидается комбинированный сигнал heap+threads: рост heapUsed/oldGen и одновременно threadCount/daemonThreadCount/startedThreadCount, waiting counts и waitedCountTotal; deadlockedCount=0.")
                .retentionMechanism("ExecutorQueueGrowthLeak: пулы удерживаются списком и не shutdown; воркеры навсегда ждут CountDownLatch, а задачи-обёртки с payload остаются в списке очереди без вытеснения.")
                .classificationRationale("Растут и число незавершающихся потоков, и удерживаемый heap-payload; оба ресурса не ограничены проектной ёмкостью и монотонны до конца окна.")
                .leakTypes("heap_retention,thread_leak,executor_queue_growth")
                .combination("combined_retention:ExecutorQueueGrowthLeak(heap+threads)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230036L)
                .param("load_band", "medium")
                .param("domain", "heap;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ExecutorQueueGrowthLeak")
                .param("mechanism", "ExtThreadsHeapLeakMechanisms.ExecutorQueueGrowthLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.0224)
                .param("churn_target_mibps", 2.0176)
                .param("churnBytes", 58767)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 36.0)
                .param("chunkMinBytes", 65536)
                .param("chunkMaxBytes", 524288)
                .param("everyNRequests", 420)
                .param("poolThreadsPerEvent", 2)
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
                .mechanism(() -> new ExtThreadsHeapLeakMechanisms.ExecutorQueueGrowthLeak())
                .build();
    }
}
