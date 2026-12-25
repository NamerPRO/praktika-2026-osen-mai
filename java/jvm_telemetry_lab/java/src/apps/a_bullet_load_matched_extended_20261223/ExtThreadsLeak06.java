package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsLeak06 {
    private ExtThreadsLeak06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_LEAK_06", "leak", "ThreadsLeak")
                .description("Thread leak PlatformThreadAccumulation: каждый 200-й запрос создаёт новый платформенный daemon-поток, который паркуется навсегда и удерживается в списке; число потоков растёт монотонно до потолка 760, страта medium.")
                .expected("threadCount/daemonThreadCount и startedThreadCount монотонно растут на сотни потоков (примерно 250–700 за окно) без завершения; heap/offheap/metaspace без устойчивого роста (кроме мелких объектов потоков).")
                .expectedGrowthPattern("threads_linear_growth_platform_threads (medium)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: устойчивый рост threadCount, daemonThreadCount, startedThreadCount и счётчиков состояний (waiting/timedWaiting), рост blockedCountTotal/waitedCountTotal; deadlockedCount=0; heapUsed стабилен.")
                .retentionMechanism("PlatformThreadAccumulation: потоки создаются в onRequest, не прерываются и ждут на CountDownLatch.await() вечно; сильные ссылки в списке механизма не дают потокам завершиться.")
                .classificationRationale("Потоки достижимы и остаются живыми до конца окна; их число не ограничено проектной ёмкостью сценария (только защитным maxThreads) и не возвращается к baseline.")
                .leakTypes("thread_leak,platform_thread_leak")
                .combination("single_retention_mechanism:PlatformThreadAccumulation+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230006L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "PlatformThreadAccumulation")
                .param("mechanism", "ExtThreadLeakMechanisms.PlatformThreadAccumulation")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.04)
                .param("churnBytes", 59419)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("everyNRequests", 200)
                .param("maxThreads", 760)
                .param("payloadBytes", 1024)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadLeakMechanisms.PlatformThreadAccumulation())
                .build();
    }
}
