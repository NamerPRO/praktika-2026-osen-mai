package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCombinedBenign07 {
    private ExtCombinedBenign07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_COMBINED_BENIGN_07", "benign", "CombinedBenign")
                .description("Combined benign VirtualThreadsFinishStreamingParse (heap;threads): на каждый запрос виртуальный поток потоково обрабатывает 4 чанка по 2 KiB (чанки умирают молодыми) и завершается; платформенные потоки не растут; страта medium.")
                .expected("heap растёт только на транзиентный churn чанков (без удержания); threadCount стабилен/ограничен после разового выхода на carrier-пул ForkJoinPool (десятки потоков, не растёт монотонно); виртуальные потоки завершаются; метаspace/offheap стабильны.")
                .expectedGrowthPattern("heap_transient_streaming_parse+virt_threads_finish (VirtualThreadsFinishStreamingParse)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Устойчивого роста heap и platform-потоков не ожидается: transient churn чанков освобождается, threadCount выходит на ограниченное плато carrier-пула, virtual threads завершаются, deadlockedCount=0.")
                .retentionMechanism("VirtualThreadsFinishStreamingParse: чанки локалены в виртуальном потоке и не удерживаются; поток завершается сразу после обработки, ThreadLocal/поля отсутствуют.")
                .classificationRationale("Аллокации короткоживущие и освобождаются, число платформенных потоков ограничено; удержания нет.")
                .leakTypes("")
                .combination("streaming_transient+virt_threads_finish:VirtualThreadsFinishStreamingParse+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230127L)
                .param("load_band", "medium")
                .param("domain", "heap;threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "VirtualThreadsFinishStreamingParse")
                .param("mechanism", "ExtCombinedBenignMechanisms.VirtualThreadsFinishStreamingParse")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.41016)
                .param("churn_target_mibps", 1.74984)
                .param("churnBytes", 43687)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("chunks", 4)
                .param("chunkKiB", 2)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCombinedBenignMechanisms.VirtualThreadsFinishStreamingParse())
                .build();
    }
}
