package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak07 {
    private ExtThreadsLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_07", "leak", "ThreadsLeak")
                .description("Thread leak PoolWithoutShutdown: каждый 420-й запрос создаёт пул Executors.newFixedThreadPool(2) с daemon-воркерами, задачи которых блокируются навсегда; shutdown() не вызывается; страта medium.")
                .expected("threadCount и daemonThreadCount растут ступенчато по 2 потока на событие (примерно 240–690 потоков), состояние воркеров WAITING; heap стабилен, кроме мелких объектов пулов.")
                .expectedGrowthPattern("threads_stepwise_growth_leaked_pools (medium)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: рост threadCount/daemonThreadCount/startedThreadCount, рост waiting/timedWaiting counts и waitedCountTotal; deadlockedCount=0; heap и offheap без утечки.")
                .retentionMechanism("PoolWithoutShutdown: потоки пула удерживаются самим пулом и статическим списком пулов; задачи бесконечно ждут на CountDownLatch.await(), shutdown()/shutdownNow() не вызываются.")
                .classificationRationale("Каждый пул остаётся достижимым и продолжает держать живые потоки; суммарное число потоков растёт с нагрузкой и не ограничено проектным лимитом приложения.")
                .leakTypes("thread_leak,executor_pool_without_shutdown")
                .combination("single_retention_mechanism:PoolWithoutShutdown+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230007L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "PoolWithoutShutdown")
                .param("mechanism", "ExtThreadLeakMechanisms.PoolWithoutShutdown")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.16)
                .param("churnBytes", 53927)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 420)
                .param("threadsPerPool", 2)
                .param("maxThreads", 760)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.PoolWithoutShutdown())
                .build();
    }
}
