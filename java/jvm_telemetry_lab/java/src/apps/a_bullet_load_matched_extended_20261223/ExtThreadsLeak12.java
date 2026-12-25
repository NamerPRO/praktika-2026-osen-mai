package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak12 {
    private ExtThreadsLeak12() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_12", "leak", "ThreadsLeak")
                .description("Thread leak PoolWithoutShutdown: каждый 420-й запрос создаёт пул Executors.newFixedThreadPool(2) с daemon-воркерами, задачи которых блокируются навсегда; shutdown() не вызывается; страта high.")
                .expected("threadCount и daemonThreadCount растут ступенчато по 2 потока на событие (примерно 240–690 потоков), состояние воркеров WAITING; heap стабилен, кроме мелких объектов пулов.")
                .expectedGrowthPattern("threads_stepwise_growth_leaked_pools (high)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: рост threadCount/daemonThreadCount/startedThreadCount, рост waiting/timedWaiting counts и waitedCountTotal; deadlockedCount=0; heap и offheap без утечки.")
                .retentionMechanism("PoolWithoutShutdown: потоки пула удерживаются самим пулом и статическим списком пулов; задачи бесконечно ждут на CountDownLatch.await(), shutdown()/shutdownNow() не вызываются.")
                .classificationRationale("Каждый пул остаётся достижимым и продолжает держать живые потоки; суммарное число потоков растёт с нагрузкой и не ограничено проектным лимитом приложения.")
                .leakTypes("thread_leak,executor_pool_without_shutdown")
                .combination("single_retention_mechanism:PoolWithoutShutdown+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230012L)
                .param("load_band", "high")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "PoolWithoutShutdown")
                .param("mechanism", "ExtThreadLeakMechanisms.PoolWithoutShutdown")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.54)
                .param("churnBytes", 66285)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 420)
                .param("threadsPerPool", 2)
                .param("maxThreads", 760)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.PoolWithoutShutdown())
                .build();
    }
}
