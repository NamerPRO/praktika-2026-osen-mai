package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCombinedBenign02 {
    private ExtCombinedBenign02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_COMBINED_BENIGN_02", "benign", "CombinedBenign")
                .description("Combined benign VirtualThreadsFinishStreamingParse (heap;threads): на каждый запрос виртуальный поток потоково обрабатывает 4 чанка по 2 KiB (чанки умирают молодыми) и завершается; платформенные потоки не растут; страта low.")
                .expected("heap растёт только на транзиентный churn чанков (без удержания); threadCount стабилен/ограничен после разового выхода на carrier-пул ForkJoinPool (десятки потоков, не растёт монотонно); виртуальные потоки завершаются; метаspace/offheap стабильны.")
                .expectedGrowthPattern("heap_transient_streaming_parse+virt_threads_finish (VirtualThreadsFinishStreamingParse)")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("Устойчивого роста heap и platform-потоков не ожидается: transient churn чанков освобождается, threadCount выходит на ограниченное плато carrier-пула, virtual threads завершаются, deadlockedCount=0.")
                .retentionMechanism("VirtualThreadsFinishStreamingParse: чанки локалены в виртуальном потоке и не удерживаются; поток завершается сразу после обработки, ThreadLocal/поля отсутствуют.")
                .classificationRationale("Аллокации короткоживущие и освобождаются, число платформенных потоков ограничено; удержания нет.")
                .leakTypes("")
                .combination("streaming_transient+virt_threads_finish:VirtualThreadsFinishStreamingParse+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230122L)
                .param("load_band", "low")
                .param("domain", "heap;threads")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "VirtualThreadsFinishStreamingParse")
                .param("mechanism", "ExtCombinedBenignMechanisms.VirtualThreadsFinishStreamingParse")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.3125)
                .param("churn_target_mibps", 1.0275)
                .param("churnBytes", 33669)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("chunks", 4)
                .param("chunkKiB", 2)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCombinedBenignMechanisms.VirtualThreadsFinishStreamingParse())
                .build();
    }
}
