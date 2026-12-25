package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeBenign10 {
    private NativeBenign10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_BENIGN_10", "benign", "native_benign")
                .description("Native benign TempDirectSpikeRelease: ограниченный пул/кольцо прямой или отображённой памяти; страта нагрузки medium.")
                .expected("Direct/mapped memory ограничена проектной ёмкостью: после заполнения выходит на плато и переиспользуется либо временно выделяется и освобождается через Cleaner; heap ограничен churn.")
                .expectedGrowthPattern("benign_native_temp_direct_spike_then_cleaner_release")
                .expectedMemoryDomain("native")
                .expectedDetection("Неограниченного роста offheap не ожидается: плато/осцилляция с освобождением; native-канал должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("TempDirectSpikeRelease: временный пик 40 MiB direct-памяти: удержание 120 с, освобождение через Cleaner; цикл 600 с.")
                .classificationRationale("Объём offheap ограничен сверху (spikeMiB=40, holdSec=120, periodSec=600; освобождение Cleaner); вытесненные/временные буферы освобождаются через Cleaner, удержание не растёт.")
                .leakTypes("")
                .combination("bounded_offheap:TempDirectSpikeRelease+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220110L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "benign")
                .param("variant", "TempDirectSpikeRelease")
                .param("mechanism", "NativeBenignMechanisms.TempDirectSpikeRelease")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.16)
                .param("churnBytes", 53927)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("spikeMiB", 40.0)
                .param("holdSec", 120.0)
                .param("periodSec", 600.0)
                .param("chunkBytes", 1048576)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeBenignMechanisms.TempDirectSpikeRelease())
                .build();
    }
}
