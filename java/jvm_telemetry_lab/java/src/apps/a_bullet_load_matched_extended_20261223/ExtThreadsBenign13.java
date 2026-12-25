package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsBenign13 {
    private ExtThreadsBenign13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_BENIGN_13", "benign", "ThreadsBenign")
                .description("Threads benign TimerTaskCancelledBounded: ограниченный ScheduledThreadPoolExecutor(2) с задержанными задачами (payload 1 KiB, 100 мс), список отслеживания ограничен 256 и чистится, stop() отменяет и завершает планировщик; страта high.")
                .expected("threadCount/daemonThreadCount ограничены 2 потоками планировщика; число отслеживаемых задач ≤ maxTracked; задачи завершаются/отменяются; heap стабилен.")
                .expectedGrowthPattern("threads_bounded_scheduled_tasks_cancelled (TimerTaskCancelledBounded)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие сигнала threads: threadCount ограничен, deadlockedCount=0; число pending-задач не растёт; heap без устойчивого роста.")
                .retentionMechanism("TimerTaskCancelledBounded: пул планировщика фиксирован; задачи короткоживущие, готовые/лишние futures удаляются и отменяются, stop() вызывает cancel и shutdownNow().")
                .classificationRationale("Число потоков и одновременно отслеживаемых задач ограничено сверху; задачи отменяются/завершаются, накопления нет.")
                .leakTypes("")
                .combination("bounded_timer_tasks:TimerTaskCancelledBounded+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230088L)
                .param("load_band", "high")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "TimerTaskCancelledBounded")
                .param("mechanism", "ExtThreadsBenignMechanisms.TimerTaskCancelledBounded")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.07812)
                .param("churn_target_mibps", 3.62188)
                .param("churnBytes", 59341)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("schedulerThreads", 2)
                .param("payloadKiB", 1)
                .param("delayMs", 100.0)
                .param("maxTracked", 256)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsBenignMechanisms.TimerTaskCancelledBounded())
                .build();
    }
}
