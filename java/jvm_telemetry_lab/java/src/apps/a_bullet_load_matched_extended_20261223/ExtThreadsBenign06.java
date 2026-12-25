package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsBenign06 {
    private ExtThreadsBenign06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_BENIGN_06", "benign", "ThreadsBenign")
                .description("Threads benign ThreadPoolNormalBounded: фиксированный пул из 4 daemon-потоков с bounded-очередью 512 и короткими задачами (payload 1 KiB, сон 5 мс); stop() завершает пул; страта medium.")
                .expected("threadCount/daemonThreadCount ограничены сверху (App workers + 4 потока пула + служебные); задачи завершаются, очередь ограничена; heap растёт только на транзиентный churn.")
                .expectedGrowthPattern("threads_bounded_fixed_pool_steady_state (ThreadPoolNormalBounded)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие сигнала threads: threadCount стабилен/ограничен, startedThreadCount растёт только на короткоживущие задачи App, deadlockedCount=0; heap без устойчивого роста.")
                .retentionMechanism("ThreadPoolNormalBounded: пул с фиксированным числом потоков и ограниченной очередью; задачи короткоживущие, stop() вызывает shutdownNow().")
                .classificationRationale("Число потоков ограничено проектной ёмкостью пула; задачи завершаются, очередь не растёт; удержания нет.")
                .leakTypes("")
                .combination("bounded_thread_pool:ThreadPoolNormalBounded+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230081L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "ThreadPoolNormalBounded")
                .param("mechanism", "ExtThreadsBenignMechanisms.ThreadPoolNormalBounded")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.03955)
                .param("churn_target_mibps", 2.00045)
                .param("churnBytes", 58267)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("poolSize", 4)
                .param("queueCapacity", 512)
                .param("taskKiB", 1)
                .param("taskSleepMs", 5.0)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsBenignMechanisms.ThreadPoolNormalBounded())
                .build();
    }
}
