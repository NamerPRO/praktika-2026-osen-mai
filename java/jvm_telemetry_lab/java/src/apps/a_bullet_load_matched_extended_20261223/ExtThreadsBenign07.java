package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtThreadsBenign07 {
    private ExtThreadsBenign07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_THREADS_BENIGN_07", "benign", "ThreadsBenign")
                .description("Threads benign ReusedHttpClientBounded: один переиспользуемый HttpClient на всё приложение с bounded daemon-пулом из 2 потоков и очередью 256; новые клиенты не создаются; страта medium.")
                .expected("threadCount/daemonThreadCount ограничены (2 потока пула + служебный selector при необходимости); clientUses растёт, число клиентов = 1; heap без устойчивого роста.")
                .expectedGrowthPattern("threads_bounded_single_http_client_steady_state (ReusedHttpClientBounded)")
                .expectedMemoryDomain("threads")
                .expectedDetection("Ожидается отсутствие сигнала threads: threadCount стабилен/ограничен, deadlockedCount=0; clientUses растёт без роста числа клиентов и потоков; heap стабилен.")
                .retentionMechanism("ReusedHttpClientBounded: единственный экземпляр HttpClient переиспользуется; пул ограничен, задачи короткие; stop() закрывает клиент и пул.")
                .classificationRationale("Клиент и пул потоков создаются один раз и ограничены; роста числа потоков/клиентов нет.")
                .leakTypes("")
                .combination("bounded_http_client:ReusedHttpClientBounded+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230082L)
                .param("load_band", "medium")
                .param("domain", "threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "ReusedHttpClientBounded")
                .param("mechanism", "ExtThreadsBenignMechanisms.ReusedHttpClientBounded")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.04614)
                .param("churn_target_mibps", 2.11386)
                .param("churnBytes", 52775)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("poolSize", 2)
                .param("queueCapacity", 256)
                .param("taskKiB", 1)
                .param("taskSleepMs", 3.0)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtThreadsBenignMechanisms.ReusedHttpClientBounded())
                .build();
    }
}
