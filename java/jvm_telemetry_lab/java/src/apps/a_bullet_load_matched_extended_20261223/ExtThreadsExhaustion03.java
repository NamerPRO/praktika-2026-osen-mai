package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsExhaustion03 {
    private ExtThreadsExhaustion03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_RESOURCE_EXHAUSTION_03", "resource_exhaustion", "ThreadsResourceExhaustion")
                .description("Resource exhaustion ThreadPoolSelfSubmitStarve: bounded-пул из 3 daemon-потоков; внешние задачи самоподчиняют вложенные задачи в тот же пул и ждут Future.get(), все воркеры застревают, очередь ограничена 64, новые запросы отклоняются; страта low.")
                .expected("threadCount ограничен (3 потока пула + App workers), activeCount=poolSize, queueDepth≤queueCapacity, rejected растёт; deadlockedCount=0; heap без устойчивого роста (транзиентные task-объекты быстро умирают).")
                .expectedGrowthPattern("threads_bounded_pool_starvation (ThreadPoolSelfSubmitStarve)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие утечки памяти/потоков: threadCount ограничен, deadlockedCount=0, waiting/blocked counts на уровне пула; queue depth ограничен 64; rejected растёт; heap стабилен.")
                .retentionMechanism("ThreadPoolSelfSubmitStarve: ограниченный пул и bounded-очередь; воркеры ждут вложенные задачи, которые не могут выполниться, но число потоков/задач ограничено; stop() вызывает shutdownNow().")
                .classificationRationale("Истощение пула/очереди (thread starvation), не утечка: ресурсы ограничены сверху, память не растёт; метка 0.")
                .leakTypes("")
                .combination("resource_exhaustion:ThreadPoolSelfSubmitStarve(threads starvation)+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230093L)
                .param("load_band", "low")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "resource_exhaustion")
                .param("variant", "ThreadPoolSelfSubmitStarve")
                .param("mechanism", "ExtThreadsExhaustionMechanisms.ThreadPoolSelfSubmitStarve")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.01758)
                .param("churn_target_mibps", 1.38242)
                .param("churnBytes", 40266)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("poolSize", 3)
                .param("queueCapacity", 64)
                .param("subtasks", 2)
                .param("nestedSleepMs", 20.0)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsExhaustionMechanisms.ThreadPoolSelfSubmitStarve())
                .build();
    }
}
