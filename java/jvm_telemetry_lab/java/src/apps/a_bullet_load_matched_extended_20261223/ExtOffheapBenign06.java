package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign06 {
    private ExtOffheapBenign06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_06", "benign", "OffheapBenign")
                .description("Offheap benign DirectPoolBoundedFill: пул direct-буферов заполняется через ExtPacing до 36 MiB за 300 с, затем только borrow-return/touch без новых аллокаций; stop() освобождает; страта medium.")
                .expected("directMemoryMiB/directCapacityMiB растут до плато ~36 MiB за 300 с и далее стабильны; heap/metaspace/threadCount стабильны; освобождение при stop().")
                .expectedGrowthPattern("offheap_benign_direct_pool_fill_then_plateau (DirectPoolBoundedFill)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Устойчивого неограниченного роста offheap не ожидается: выход на плато ~36 MiB после 300 с; direct-канал benign; heap/metaspace/threads стабильны.")
                .retentionMechanism("DirectPoolBoundedFill: пул ограничен целевой ёмкостью 36 MiB; после заполнения новые буферы не выделяются, выдача/возврат переиспользуют существующие.")
                .classificationRationale("Объём offheap ограничен проектной ёмкостью пула и выходит на плато; вытеснения/утечки нет.")
                .leakTypes("")
                .combination("bounded_offheap_pool:DirectPoolBoundedFill+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230111L)
                .param("load_band", "medium")
                .param("domain", "offheap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "DirectPoolBoundedFill")
                .param("mechanism", "ExtOffheapBenignMechanisms.DirectPoolBoundedFill")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.04)
                .param("churnBytes", 59419)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 36.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 2097152)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.DirectPoolBoundedFill())
                .build();
    }
}
