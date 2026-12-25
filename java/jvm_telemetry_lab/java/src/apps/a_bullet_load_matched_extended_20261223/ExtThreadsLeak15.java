package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak15 {
    private ExtThreadsLeak15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_15", "leak", "ThreadsLeak")
                .description("Thread leak ThreadGroupThreadLocalRetention: каждый 280-й запрос создаёт новую ThreadGroup и daemon-поток в ней, который кладёт byte[4096] в ThreadLocal и остаётся жив навсегда; страта high.")
                .expected("Растут threadCount/daemonThreadCount/startedThreadCount (примерно 180–510 потоков) и число ThreadGroup; каждый поток удерживает ThreadLocal-значение 4 KiB (небольшая добавка к heap); потоки в WAITING.")
                .expectedGrowthPattern("threads_linear_growth_threadgroups_threadlocal (high)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: рост threadCount, daemonThreadCount, startedThreadCount, waiting counts; waitedCountTotal растёт; deadlockedCount=0; heap без значимого устойчивого роста (ThreadLocal-объём ограничен числом потоков).")
                .retentionMechanism("ThreadGroupThreadLocalRetention: ThreadGroup и Thread удерживаются списками; каждый поток содержит ThreadLocalMap с byte[4096] и бесконечно ждёт на CountDownLatch.await().")
                .classificationRationale("Группы и потоки не освобождаются, их число растёт с запросами; удержание ThreadLocal на долгоживущих потоках не ограничено проектной ёмкостью.")
                .leakTypes("thread_leak,threadgroup_retention,threadlocal_retention")
                .combination("single_retention_mechanism:ThreadGroupThreadLocalRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230015L)
                .param("load_band", "high")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ThreadGroupThreadLocalRetention")
                .param("mechanism", "ExtThreadLeakMechanisms.ThreadGroupThreadLocalRetention")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.00112)
                .param("churn_target_mibps", 3.59888)
                .param("churnBytes", 47171)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 280)
                .param("threadsPerGroup", 1)
                .param("maxThreads", 700)
                .param("threadLocalBytes", 4096)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.ThreadGroupThreadLocalRetention())
                .build();
    }
}
