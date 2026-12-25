package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign02 {
    private NativeBenign02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_02", "benign", "native_benign")
                .description("Native benign TempDirectSpikeRelease: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки low.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_temp_direct_spike_then_cleaner_release")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("TempDirectSpikeRelease: временный пик 32 MiB direct-памяти: накопление, удержание 90 с, освобождение через Cleaner; цикл 450 с.")
                .classificationRationale("Объём offheap ограничен сверху (spikeMiB=32, holdSec=90, periodSec=450; освобождение прямым вызовом Cleaner); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:TempDirectSpikeRelease+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220102L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "TempDirectSpikeRelease")
                .param("mechanism", "NativeBenignMechanisms.TempDirectSpikeRelease")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.34)
                .param("churnBytes", 43909)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("spikeMiB", 32.0)
                .param("holdSec", 90.0)
                .param("periodSec", 450.0)
                .param("chunkBytes", 1048576)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.TempDirectSpikeRelease())
                .build();
    }
}
