package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsHeapLeak10 {
    private ExtThreadsHeapLeak10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_HEAP_LEAK_10", "leak", "ThreadsHeapLeak")
                .description("Threads+heap leak GrowingPoolTaskPayloadLeak: пул наращивает corePoolSize и daemon-воркеры каждые 420 запросов; воркеры блокируются навсегда, а paced-задачи с payload (~32 MiB) ждут в LinkedBlockingQueue; страта medium.")
                .expected("heap растёт до ~32 MiB в задачах ожидания; threadCount/daemonThreadCount/startedThreadCount растут на ~120–340 потоков; потоки в WAITING; offheap/metaspace стабильны.")
                .expectedGrowthPattern("heap_sawtooth_cumulative:+32MiB_waiting_tasks+thread_count_growth (GrowingPoolTaskPayloadLeak)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Ожидается комбинированный сигнал heap+threads: рост heapUsed/oldGen и threadCount/daemonThreadCount/startedThreadCount, waiting counts; deadlockedCount=0; очередь пула растёт, но потоков ограниченное число на событие.")
                .retentionMechanism("GrowingPoolTaskPayloadLeak: пул не shutdown; каждый шаг увеличивает corePoolSize и запускает ещё один daemon-воркер, навсегда блокируемый на latch; payload-задачи удерживаются списком waitingTasks.")
                .classificationRationale("Потоки и отложенные payload-задачи накапливаются монотонно и не освобождаются; проектного ограничения на число воркеров и длину очереди нет.")
                .leakTypes("heap_retention,thread_leak,growing_pool,task_payload_retention")
                .combination("combined_retention:GrowingPoolTaskPayloadLeak(heap+threads)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230040L)
                .param("load_band", "medium")
                .param("domain", "heap;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "GrowingPoolTaskPayloadLeak")
                .param("mechanism", "ExtThreadsHeapLeakMechanisms.GrowingPoolTaskPayloadLeak")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.01991)
                .param("churn_target_mibps", 2.18009)
                .param("churnBytes", 38100)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 32.0)
                .param("chunkMinBytes", 32768)
                .param("chunkMaxBytes", 262144)
                .param("everyNRequests", 420)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsHeapLeakMechanisms.GrowingPoolTaskPayloadLeak())
                .build();
    }
}
