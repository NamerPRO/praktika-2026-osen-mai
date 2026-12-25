package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtLegacyHeapLeak07 {
    private ExtLegacyHeapLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_LEGACY_HEAP_LEAK_EXTRA_07", "leak", "LegacyHeapLeakExtra")
                .description("Legacy heap leak ObserverListenerTimerRetention (old228 ObserverLeak + TimerSseLeak): paced-payload (~36 MiB) захватывается слушателями и периодическими задачами планировщика, которые никогда не отменяются; heap растёт; threads ограничены фиксированным пулом 2; страта medium.")
                .expected("heapUsed/oldGen растут примерно на 36 MiB через замыкания слушателей и задачи scheduleAtFixedRate; threadCount остаётся ограниченным (2 потока планировщика); метаspace/offheap стабильны.")
                .expectedGrowthPattern("heap_delayed:+36MiB_observer_timer_tasks (ObserverListenerTimerRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост heapUsed/oldGen; threadCount стабилен (2 потока таймера); JFR retention покажет слушателей/периодические задачи.")
                .retentionMechanism("ObserverListenerTimerRetention: список слушателей и список ScheduledFuture зомби-задач удерживают payload; задачи не отменяются (cancel не вызывается) и список не очищается.")
                .classificationRationale("Слушатели не отписываются, периодические задачи не отменяются и удерживают payload бесконечно; рост heap монотонен.")
                .leakTypes("heap_retention,observer_listener_leak,uncancelled_periodic_tasks")
                .combination("single_retention_mechanism:ObserverListenerTimerRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230067L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ObserverListenerTimerRetention")
                .param("mechanism", "ExtLegacyHeapLeakMechanisms.ObserverListenerTimerRetention")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.0224)
                .param("churn_target_mibps", 2.1376)
                .param("churnBytes", 53368)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 36.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 65536)
                .param("timerPeriodMs", 5000)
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
                .mechanism(() -> new ExtLegacyHeapLeakMechanisms.ObserverListenerTimerRetention())
                .build();
    }
}
