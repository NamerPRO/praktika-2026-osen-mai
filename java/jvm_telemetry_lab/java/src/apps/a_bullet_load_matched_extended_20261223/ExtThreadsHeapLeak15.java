package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsHeapLeak15 {
    private ExtThreadsHeapLeak15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_HEAP_LEAK_15", "leak", "ThreadsHeapLeak")
                .description("Threads+heap leak GrowingPoolTaskPayloadLeak: пул наращивает corePoolSize и daemon-воркеры каждые 420 запросов; воркеры блокируются навсегда, а paced-задачи с payload (~32 MiB) ждут в LinkedBlockingQueue; страта high.")
                .expected("heap растёт до ~32 MiB в задачах ожидания; threadCount/daemonThreadCount/startedThreadCount растут на ~120–340 потоков; потоки в WAITING; offheap/metaspace стабильны.")
                .expectedGrowthPattern("heap_sawtooth_cumulative:+32MiB_waiting_tasks+thread_count_growth (GrowingPoolTaskPayloadLeak)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Ожидается комбинированный сигнал heap+threads: рост heapUsed/oldGen и threadCount/daemonThreadCount/startedThreadCount, waiting counts; deadlockedCount=0; очередь пула растёт, но потоков ограниченное число на событие.")
                .retentionMechanism("GrowingPoolTaskPayloadLeak: пул не shutdown; каждый шаг увеличивает corePoolSize и запускает ещё один daemon-воркер, навсегда блокируемый на latch; payload-задачи удерживаются списком waitingTasks.")
                .classificationRationale("Потоки и отложенные payload-задачи накапливаются монотонно и не освобождаются; проектного ограничения на число воркеров и длину очереди нет.")
                .leakTypes("heap_retention,thread_leak,growing_pool,task_payload_retention")
                .combination("combined_retention:GrowingPoolTaskPayloadLeak(heap+threads)+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230045L)
                .param("load_band", "high")
                .param("domain", "heap;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "GrowingPoolTaskPayloadLeak")
                .param("mechanism", "ExtThreadsHeapLeakMechanisms.GrowingPoolTaskPayloadLeak")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.01991)
                .param("churn_target_mibps", 3.58009)
                .param("churnBytes", 46925)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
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
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsHeapLeakMechanisms.GrowingPoolTaskPayloadLeak())
                .build();
    }
}
