package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsExhaustion01 {
    private ExtThreadsExhaustion01() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_RESOURCE_EXHAUSTION_01", "resource_exhaustion", "ThreadsResourceExhaustion")
                .description("Resource exhaustion MonitorDeadlockTwoLock: два daemon-потока захватывают lockA/lockB в противоположном порядке и навсегда взаимоблокируются; held-буфер 4 MiB создаётся один раз; HTTP-сервер и /state,/scenario/stop,/shutdown остаются управляемыми; страта low.")
                .expected("deadlockedCount=2 (monitor deadlock), blockedCount/blockedCountTotal и blockedTimeMsTotal растут; threadCount увеличивается на 2 и стабилизируется; heap/offheap/metaspace без устойчивого роста.")
                .expectedGrowthPattern("threads_deadlock_constant (MonitorDeadlockTwoLock)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается сигнал threads-домена: deadlockedCount≥2 и monitorDeadlockedCount≥2, blocked counts >0; threadCount стабилен после старта; heap стабилен; управляющие HTTP-эндпоинты отвечают.")
                .retentionMechanism("MonitorDeadlockTwoLock: два daemon-потока навсегда блокируются на мониторах в циклическом порядке; удерживаемый held-буфер фиксирован (4 MiB), роста памяти нет.")
                .classificationRationale("Это истощение/взаимоблокировка потоков (resource_exhaustion), не утечка памяти: число потоков и heap не растут неограниченно, метка 0.")
                .leakTypes("")
                .combination("resource_exhaustion:MonitorDeadlockTwoLock(threads deadlock)+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230091L)
                .param("load_band", "low")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "resource_exhaustion")
                .param("variant", "MonitorDeadlockTwoLock")
                .param("mechanism", "ExtThreadsExhaustionMechanisms.MonitorDeadlockTwoLock")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.58)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.28)
                .param("churnBytes", 47935)
                .param("target_mean_rps", 28.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("heldMiB", 4)
                .param("sleepMs", 50.0)
                .profile(GrowthProfile.constant())
                .load(28.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsExhaustionMechanisms.MonitorDeadlockTwoLock())
                .build();
    }
}
