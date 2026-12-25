package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsHeapLeak04 {
    private ExtThreadsHeapLeak04() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_HEAP_LEAK_04", "leak", "ThreadsHeapLeak")
                .description("Threads+heap leak SelfSubmitStuckPoolPayloadLeak: каждый 420-й запрос создаёт пул из 2 daemon-потоков, которые самоподчиняют задачи и ждут Future.get() в bounded-очереди, застревая навсегда; paced-payload (~36 MiB) копится в backlog; страта low.")
                .expected("heap растёт до ~36 MiB в задачах backlog; threadCount/daemonThreadCount/startedThreadCount растут на ~240–690 потоков; потоки в WAITING на Future.get(); offheap/metaspace стабильны.")
                .expectedGrowthPattern("heap_stepwise:+36MiB_queued_payload+thread_count_growth (SelfSubmitStuckPoolPayloadLeak)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Ожидается комбинированный сигнал heap+threads: рост heapUsed/oldGen и threadCount/daemonThreadCount/startedThreadCount, waiting/blocked counts; deadlockedCount=0 (нет цикла мониторов); bounded-очередь пула не даёт OOM.")
                .retentionMechanism("SelfSubmitStuckPoolPayloadLeak: пулы не shutdown, их воркеры ждут завершения вложенных задач, застрявших в ограниченной очереди; payload-задачи удерживаются списком backlog.")
                .classificationRationale("Потоки не завершаются, а payload-задачи не выполняются и не освобождаются; число потоков и удерживаемый heap растут без ограничения.")
                .leakTypes("heap_retention,thread_leak,self_submit_starvation,queued_task_retention")
                .combination("combined_retention:SelfSubmitStuckPoolPayloadLeak(heap+threads)+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230034L)
                .param("load_band", "low")
                .param("domain", "heap;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "SelfSubmitStuckPoolPayloadLeak")
                .param("mechanism", "ExtThreadsHeapLeakMechanisms.SelfSubmitStuckPoolPayloadLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.56)
                .param("extra_alloc_mibps_est", 0.0224)
                .param("churn_target_mibps", 1.2376)
                .param("churnBytes", 32443)
                .param("target_mean_rps", 40.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 36.0)
                .param("chunkMinBytes", 65536)
                .param("chunkMaxBytes", 524288)
                .param("everyNRequests", 420)
                .param("poolThreads", 2)
                .param("queueCapacity", 256)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(40.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsHeapLeakMechanisms.SelfSubmitStuckPoolPayloadLeak())
                .build();
    }
}
