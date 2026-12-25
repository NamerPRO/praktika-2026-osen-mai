package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsBenign09 {
    private ExtThreadsBenign09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_BENIGN_09", "benign", "ThreadsBenign")
                .description("Threads benign VirtualThreadsFinishBounded: на каждый запрос стартует короткоживущий виртуальный поток с локальной схемой 1 KiB, который сразу завершается и ничего не удерживает; страта medium.")
                .expected("Платформенный threadCount/daemonThreadCount остаётся ограниченным: возможен разовый выход на пул carrier-потоков ForkJoinPool виртуальных потоков (не больше параллелизма JVM, десятки потоков) и плато; виртуальные потоки завершаются (virtualStarted≈virtualCompleted); heap без устойчивого роста.")
                .expectedGrowthPattern("threads_bounded_virtual_threads_finish (VirtualThreadsFinishBounded)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие сигнала threads: platform threadCount стабилен/ограничен после разового шага carrier-пула, deadlockedCount=0, waiting/blocked не растут монотонно; heap стабилен; в метаданных virtualStarted растёт и близок к completed.")
                .retentionMechanism("VirtualThreadsFinishBounded: виртуальные потоки короткоживущие и не удерживаются; ThreadLocal/локальные массивы умирают вместе с потоком.")
                .classificationRationale("Число одновременно живых потоков ограничено, виртуальные потоки завершаются сразу; удержания нет.")
                .leakTypes("")
                .combination("bounded_virtual_threads:VirtualThreadsFinishBounded+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230084L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "VirtualThreadsFinishBounded")
                .param("mechanism", "ExtThreadsBenignMechanisms.VirtualThreadsFinishBounded")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.1582)
                .param("churn_target_mibps", 1.8418)
                .param("churnBytes", 35764)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("schemaKiB", 1)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsBenignMechanisms.VirtualThreadsFinishBounded())
                .build();
    }
}
