package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCrossDomainLeak10 {
    private ExtCrossDomainLeak10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_CROSS_DOMAIN_LEAK_10", "leak", "CrossDomainLeak")
                .description("Cross-domain leak ConnectionStreamAndThreadLeak (threads;native): незакрытые соединения удерживают direct socket-буферы (paced ~26 MiB) и FakeStream-обёртки, а каждый 420-й запрос добавляет незавершающийся daemon-поток; страта medium.")
                .expected("directMemoryMiB/directCapacityMiB растут примерно на 26 MiB; threadCount/daemonThreadCount/startedThreadCount растут на ~120–340 потоков; небольшой рост heap на stream-обёртки; metaspace стабилен.")
                .expectedGrowthPattern("direct_bursty:+26MiB_unclosed_connections+thread_count_growth (ConnectionStreamAndThreadLeak)")
                .expectedMemoryDomain("threads,native")
                .expectedDetection("Ожидается комбинированный сигнал threads+native: рост threadCount/daemonThreadCount/startedThreadCount, waiting counts и directMemoryMiB/directCapacityMiB/container RSS; metaspace стабилен; deadlockedCount=0.")
                .retentionMechanism("ConnectionStreamAndThreadLeak: каждый paced-чанк оформляется как открытое соединение с direct-буфером и FakeStream-обёрткой, списки не очищаются; daemon-потоки удерживаются списком и спят вечно.")
                .classificationRationale("Ресурсы соединений/потоков не закрываются и накапливаются; direct-память и число потоков монотонно растут до конца окна.")
                .leakTypes("thread_leak,native_retention,direct_buffer_leak,unclosed_connection,stream_resource_leak")
                .combination("combined_retention:ConnectionStreamAndThreadLeak(threads+native)+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230055L)
                .param("load_band", "medium")
                .param("domain", "threads;native")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ConnectionStreamAndThreadLeak")
                .param("mechanism", "ExtCrossDomainLeakMechanisms.ConnectionStreamAndThreadLeak")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.00111)
                .param("churn_target_mibps", 2.19889)
                .param("churnBytes", 38428)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 26.0)
                .param("chunkMinBytes", 262144)
                .param("chunkMaxBytes", 524288)
                .param("everyNRequests", 420)
                .param("streamBufferKiB", 4)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCrossDomainLeakMechanisms.ConnectionStreamAndThreadLeak())
                .build();
    }
}
