package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign07 {
    private HeapBenign07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_07", "benign", "heap_benign")
                .description("Heap benign TempSpikeRelease: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_periodic_spike_alloc_hold_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("TempSpikeRelease: временный пик 28 MiB: накопление, удержание 90 с, полное освобождение ссылок; цикл 900 с (2 цикла).")
                .classificationRationale("Ёмкость/время удержания ограничены (spikeMiB=28, holdSec=90, periodSec=900, chunkBytes=128KiB (не humongous); после фазы удержания список очищается); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:TempSpikeRelease+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220007L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "TempSpikeRelease")
                .param("mechanism", "HeapBenignMechanisms.TempSpikeRelease")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.68)
                .param("extra_alloc_mibps_est", 0.03111)
                .param("churn_target_mibps", 1.34889)
                .param("churnBytes", 25717)
                .param("target_mean_rps", 55.0)
                .param("profile_mean_factor", 1.23067)
                .param("load_window_offset_sec", 622.0)
                .param("spikeMiB", 28.0)
                .param("holdSec", 90.0)
                .param("periodSec", 900.0)
                .param("chunkBytes", 131072)
                .profile(GrowthProfile.rampThenPlateau(1200.0, 1.25, 0.0))
                .load(44.6912, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.TempSpikeRelease())
                .build();
    }
}
