package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign18 {
    private NativeBenign18() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_18", "benign", "native_benign")
                .description("Native benign TempDirectSpikeRelease: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки high.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_temp_direct_spike_then_cleaner_release")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("TempDirectSpikeRelease: временный пик 20 MiB direct-памяти: удержание 60 с, освобождение Cleaner; цикл 300 с.")
                .classificationRationale("Объём offheap ограничен сверху (spikeMiB=20, holdSec=60, periodSec=300; освобождение Cleaner); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:TempDirectSpikeRelease+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220118L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "TempDirectSpikeRelease")
                .param("mechanism", "NativeBenignMechanisms.TempDirectSpikeRelease")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.54)
                .param("churnBytes", 66285)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("spikeMiB", 20.0)
                .param("holdSec", 60.0)
                .param("periodSec", 300.0)
                .param("chunkBytes", 1048576)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.TempDirectSpikeRelease())
                .build();
    }
}
