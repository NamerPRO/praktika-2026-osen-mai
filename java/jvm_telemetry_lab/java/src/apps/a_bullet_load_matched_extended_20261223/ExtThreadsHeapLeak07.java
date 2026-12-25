package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsHeapLeak07 {
    private ExtThreadsHeapLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_HEAP_LEAK_07", "leak", "ThreadsHeapLeak")
                .description("Threads+heap leak ThreadLocalPoolAccumulationLeak: каждый 420-й запрос добавляет однопоточный пул (daemon), а paced-payload (~34 MiB) складывается в ThreadLocal-списки воркеров без remove(); задержка 300 с; страта medium.")
                .expected("heap растёт до ~34 MiB в ThreadLocal<ArrayList<byte[]>> живых воркеров; threadCount/daemonThreadCount/startedThreadCount растут на ~120–340 потоков; потоки в TIMED_WAITING; метаspace/offheap стабильны.")
                .expectedGrowthPattern("heap_delayed:+34MiB_threadlocal_accumulation+thread_count_growth (ThreadLocalPoolAccumulationLeak)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Ожидается комбинированный сигнал heap+threads: рост heapUsed/oldGen и threadCount/daemonThreadCount/startedThreadCount, timedWaiting counts; deadlockedCount=0; JFR retention укажет ThreadLocal/потоки.")
                .retentionMechanism("ThreadLocalPoolAccumulationLeak: воркеры удерживаются пулами без shutdown; каждый воркер добавляет payload в собственный ThreadLocal-список и никогда его не очищает (remove() не вызывается).")
                .classificationRationale("Payload достижим через ThreadLocalMap живых потоков; число потоков и объём ThreadLocal-списков растут без ограничения и не освобождаются.")
                .leakTypes("heap_retention,thread_leak,threadlocal_accumulation,executor_pool_without_shutdown")
                .combination("combined_retention:ThreadLocalPoolAccumulationLeak(heap+threads)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230037L)
                .param("load_band", "medium")
                .param("domain", "heap;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ThreadLocalPoolAccumulationLeak")
                .param("mechanism", "ExtThreadsHeapLeakMechanisms.ThreadLocalPoolAccumulationLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.02116)
                .param("churn_target_mibps", 2.13884)
                .param("churnBytes", 53399)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 34.0)
                .param("chunkMinBytes", 65536)
                .param("chunkMaxBytes", 262144)
                .param("everyNRequests", 420)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsHeapLeakMechanisms.ThreadLocalPoolAccumulationLeak())
                .build();
    }
}
