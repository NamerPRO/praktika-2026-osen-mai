package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak05 {
    private ExtThreadsLeak05() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_05", "leak", "ThreadsLeak")
                .description("Thread leak ThreadGroupThreadLocalRetention: каждый 280-й запрос создаёт новую ThreadGroup и daemon-поток в ней, который кладёт byte[4096] в ThreadLocal и остаётся жив навсегда; страта low.")
                .expected("Растут threadCount/daemonThreadCount/startedThreadCount (примерно 180–510 потоков) и число ThreadGroup; каждый поток удерживает ThreadLocal-значение 4 KiB (небольшая добавка к heap); потоки в WAITING.")
                .expectedGrowthPattern("threads_linear_growth_threadgroups_threadlocal (low)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: рост threadCount, daemonThreadCount, startedThreadCount, waiting counts; waitedCountTotal растёт; deadlockedCount=0; heap без значимого устойчивого роста (ThreadLocal-объём ограничен числом потоков).")
                .retentionMechanism("ThreadGroupThreadLocalRetention: ThreadGroup и Thread удерживаются списками; каждый поток содержит ThreadLocalMap с byte[4096] и бесконечно ждёт на CountDownLatch.await().")
                .classificationRationale("Группы и потоки не освобождаются, их число растёт с запросами; удержание ThreadLocal на долгоживущих потоках не ограничено проектной ёмкостью.")
                .leakTypes("thread_leak,threadgroup_retention,threadlocal_retention")
                .combination("single_retention_mechanism:ThreadGroupThreadLocalRetention+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230005L)
                .param("load_band", "low")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ThreadGroupThreadLocalRetention")
                .param("mechanism", "ExtThreadLeakMechanisms.ThreadGroupThreadLocalRetention")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.66)
                .param("extra_alloc_mibps_est", 0.00063)
                .param("churn_target_mibps", 1.35937)
                .param("churnBytes", 31676)
                .param("target_mean_rps", 45.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 280)
                .param("threadsPerGroup", 1)
                .param("maxThreads", 700)
                .param("threadLocalBytes", 4096)
                .profile(GrowthProfile.sawtooth(0.0012, 300.0))
                .load(45.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.ThreadGroupThreadLocalRetention())
                .build();
    }
}
