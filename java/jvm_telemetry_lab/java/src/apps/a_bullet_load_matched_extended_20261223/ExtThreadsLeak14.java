package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak14 {
    private ExtThreadsLeak14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_14", "leak", "ThreadsLeak")
                .description("Thread leak BlockedForeverWait: каждый 250-й запрос создаёт daemon-поток, который входит в synchronized(LOCK) и навсегда остаётся в LOCK.wait(); никто не вызывает notify; страта high.")
                .expected("threadCount/daemonThreadCount/startedThreadCount растут монотонно (примерно 200–580 потоков); растёт waitingCount и waitedCountTotal, blockedCount/blockedTime отражают вход в монитор; deadlockedCount=0.")
                .expectedGrowthPattern("threads_linear_growth_blocked_waiters (high)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена по threadCount/daemonThreadCount/startedThreadCount и состоянию WAITING, а также waitedCountTotal; deadlockedCount=0 (цикла ожидания нет), heap/offheap/metaspace стабильны.")
                .retentionMechanism("BlockedForeverWait: потоки удерживаются списком и навсегда паркуются в Object.wait() на общем мониторе; прерывания игнорируются и поток не завершается.")
                .classificationRationale("Живые потоки остаются заблокированными без ограничения по числу и не освобождаются до конца окна; это утечка потоков, а не временная конкуренция.")
                .leakTypes("thread_leak,blocked_waiter_thread_leak")
                .combination("single_retention_mechanism:BlockedForeverWait+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230014L)
                .param("load_band", "high")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "BlockedForeverWait")
                .param("mechanism", "ExtThreadLeakMechanisms.BlockedForeverWait")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.6)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.3)
                .param("churnBytes", 48060)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 250)
                .param("maxThreads", 800)
                .profile(GrowthProfile.sawtooth(0.001, 450.0))
                .load(72.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.BlockedForeverWait())
                .build();
    }
}
