package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsBenign05 {
    private ExtThreadsBenign05() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_BENIGN_05", "benign", "ThreadsBenign")
                .description("Threads benign BoundedScheduledCachedPool: пул с core=2 max=6, allowCoreThreadTimeOut(true), keepAlive 2 с и bounded-очередью 256; idle-потоки завершаются, stop() гасит пул; страта low.")
                .expected("threadCount/daemonThreadCount ограничены сверху (≤6 потоков пула плюс App workers), idle-потоки возвращаются к baseline; heap без устойчивого роста.")
                .expectedGrowthPattern("threads_bounded_cached_pool_with_idle_timeout (BoundedScheduledCachedPool)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие сигнала threads: threadCount ограничен maxPoolSize и снижается при простое, deadlockedCount=0; heap стабилен.")
                .retentionMechanism("BoundedScheduledCachedPool: число потоков ограничено maxPoolSize, очередь ограничена, core-потоки завершаются по idle timeout; stop() вызывает shutdownNow().")
                .classificationRationale("Пул и очередь имеют жёсткие верхние границы, idle-потоки освобождаются; удержания потоков нет.")
                .leakTypes("")
                .combination("bounded_cached_pool:BoundedScheduledCachedPool+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230080L)
                .param("load_band", "low")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "BoundedScheduledCachedPool")
                .param("mechanism", "ExtThreadsBenignMechanisms.BoundedScheduledCachedPool")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.66)
                .param("extra_alloc_mibps_est", 0.04944)
                .param("churn_target_mibps", 1.31056)
                .param("churnBytes", 30538)
                .param("target_mean_rps", 45.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("corePoolSize", 2)
                .param("maxPoolSize", 6)
                .param("keepAliveSec", 2.0)
                .param("queueCapacity", 256)
                .param("taskKiB", 1)
                .param("taskSleepMs", 8.0)
                .profile(GrowthProfile.sawtooth(0.0012, 300.0))
                .load(45.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsBenignMechanisms.BoundedScheduledCachedPool())
                .build();
    }
}
