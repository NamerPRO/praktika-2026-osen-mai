package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsHeapLeak13 {
    private ExtThreadsHeapLeak13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_HEAP_LEAK_13", "leak", "ThreadsHeapLeak")
                .description("Threads+heap leak ListenerQueueWithWorkersLeak: paced-payload (~38 MiB) захватывается слушателями и складывается в очередь событий, а каждый 420-й запрос добавляет daemon-поток-подписчик, который никогда не завершается; страта high.")
                .expected("heap растёт до ~38 MiB через замыкания слушателей и очередь событий; threadCount/daemonThreadCount/startedThreadCount растут на ~120–340 потоков; потоки в TIMED_WAITING на wait(100); страта high.")
                .expectedGrowthPattern("heap_bursty:+38MiB_listener_queue+thread_count_growth (ListenerQueueWithWorkersLeak)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Ожидается комбинированный сигнал heap+threads: рост heapUsed/oldGen, threadCount, daemonThreadCount, startedThreadCount, timedWaiting counts; deadlockedCount=0; JFR retention покажет Listener/Queue.")
                .retentionMechanism("ListenerQueueWithWorkersLeak: слушатели-замыкания и ArrayDeque событий удерживаются списками без отписки; потоки-подписчики удерживаются списком и бесконечно ждут на мониторе.")
                .classificationRationale("Очередь событий и реестр слушателей не ограничены и не очищаются; число потоков-подписчиков растёт с нагрузкой и не возвращается к baseline.")
                .leakTypes("heap_retention,listener_leak,unbounded_queue,thread_leak")
                .combination("combined_retention:ListenerQueueWithWorkersLeak(heap+threads)+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230043L)
                .param("load_band", "high")
                .param("domain", "heap;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ListenerQueueWithWorkersLeak")
                .param("mechanism", "ExtThreadsHeapLeakMechanisms.ListenerQueueWithWorkersLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.02491)
                .param("churn_target_mibps", 3.67509)
                .param("churnBytes", 60213)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 38.0)
                .param("chunkMinBytes", 32768)
                .param("chunkMaxBytes", 131072)
                .param("everyNRequests", 420)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsHeapLeakMechanisms.ListenerQueueWithWorkersLeak())
                .build();
    }
}
