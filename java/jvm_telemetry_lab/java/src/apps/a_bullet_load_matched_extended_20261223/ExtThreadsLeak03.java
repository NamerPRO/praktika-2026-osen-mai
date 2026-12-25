package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak03 {
    private ExtThreadsLeak03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_03", "leak", "ThreadsLeak")
                .description("Thread leak TimerNeverCancelled: каждый 300-й запрос создаёт java.util.Timer с daemon-потоком и задачей scheduleAtFixedRate; Timer не отменяется и удерживается списком; страта low.")
                .expected("threadCount/daemonThreadCount и startedThreadCount растут на один Timer-поток на событие (примерно 170–480 потоков); потоки в TIMED_WAITING; heap стабилен.")
                .expectedGrowthPattern("threads_linear_growth_timer_threads (low)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: рост threadCount, daemonThreadCount, startedThreadCount, timedWaiting count и waitedCountTotal; deadlockedCount=0; метаspace/offheap/heap без роста.")
                .retentionMechanism("TimerNeverCancelled: объект Timer удерживается в списке и держит живой поток планировщика; cancel() не вызывается, периодическая задача выполняется до конца окна.")
                .classificationRationale("Timer-потоки не завершаются и накапливаются без ограничения; периодические задачи не отменяются, что соответствует классической утечке потоков таймеров/SSE.")
                .leakTypes("thread_leak,timer_thread_leak,uncancelled_timer")
                .combination("single_retention_mechanism:TimerNeverCancelled+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230003L)
                .param("load_band", "low")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "TimerNeverCancelled")
                .param("mechanism", "ExtThreadLeakMechanisms.TimerNeverCancelled")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.4)
                .param("churnBytes", 40778)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 300)
                .param("timerPeriodMs", 1000)
                .param("maxThreads", 760)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.TimerNeverCancelled())
                .build();
    }
}
