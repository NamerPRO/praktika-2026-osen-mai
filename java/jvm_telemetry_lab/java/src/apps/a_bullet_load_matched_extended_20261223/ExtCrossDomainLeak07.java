package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCrossDomainLeak07 {
    private ExtCrossDomainLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_CROSS_DOMAIN_LEAK_07", "leak", "CrossDomainLeak")
                .description("Cross-domain leak HttpClientAndThreadsLeak (threads;native): каждый 900-й запрос создаёт новый java.net.http.HttpClient с собственным daemon-пулом (не закрывается) и добавляет поток; параллельно paced direct-буферы (~24 MiB) удерживаются как буферы соединений; страта medium.")
                .expected("threadCount/daemonThreadCount/startedThreadCount растут (несколько десятков–сотен потоков от клиентов и их пулов); directMemoryMiB/directCapacityMiB растут примерно на 24 MiB; heap/metaspace стабильны.")
                .expectedGrowthPattern("direct_delayed:+24MiB+client_threads_growth (HttpClientAndThreadsLeak)")
                .expectedMemoryDomain("threads,native")
                .expectedDetection("Ожидается комбинированный сигнал threads+native: рост threadCount/daemonThreadCount/startedThreadCount и directMemoryMiB/directCapacityMiB/container RSS; deadlockedCount=0; heap/metaspace стабильны.")
                .retentionMechanism("HttpClientAndThreadsLeak: объекты HttpClient и их executor-пулы удерживаются списками без close()/shutdown(); direct-буферы удерживаются списком и page-touched.")
                .classificationRationale("Клиенты, их потоки и прямые буферы не освобождаются и накапливаются с нагрузкой; ограничения на число клиентов/потоков/буферов нет.")
                .leakTypes("thread_leak,http_client_leak,native_retention,direct_buffer_leak")
                .combination("combined_retention:HttpClientAndThreadsLeak(threads+native)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230052L)
                .param("load_band", "medium")
                .param("domain", "threads;native")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "HttpClientAndThreadsLeak")
                .param("mechanism", "ExtCrossDomainLeakMechanisms.HttpClientAndThreadsLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.003)
                .param("churn_target_mibps", 2.157)
                .param("churnBytes", 53852)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 24.0)
                .param("chunkMinBytes", 262144)
                .param("chunkMaxBytes", 524288)
                .param("everyNRequests", 900)
                .param("threadsPerClient", 1)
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
                .mechanism(() -> new ExtCrossDomainLeakMechanisms.HttpClientAndThreadsLeak())
                .build();
    }
}
