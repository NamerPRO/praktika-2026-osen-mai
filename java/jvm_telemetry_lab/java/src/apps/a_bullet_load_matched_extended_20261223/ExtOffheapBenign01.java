package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign01 {
    private ExtOffheapBenign01() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_01", "benign", "OffheapBenign")
                .description("Offheap benign DirectPoolBoundedFill: пул direct-буферов заполняется через ExtPacing до 36 MiB за 300 с, затем только borrow-return/touch без новых аллокаций; stop() освобождает; страта low.")
                .expected("directMemoryMiB/directCapacityMiB растут до плато ~36 MiB за 300 с и далее стабильны; heap/metaspace/threadCount стабильны; освобождение при stop().")
                .expectedGrowthPattern("offheap_benign_direct_pool_fill_then_plateau (DirectPoolBoundedFill)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Устойчивого неограниченного роста offheap не ожидается: выход на плато ~36 MiB после 300 с; direct-канал benign; heap/metaspace/threads стабильны.")
                .retentionMechanism("DirectPoolBoundedFill: пул ограничен целевой ёмкостью 36 MiB; после заполнения новые буферы не выделяются, выдача/возврат переиспользуют существующие.")
                .classificationRationale("Объём offheap ограничен проектной ёмкостью пула и выходит на плато; вытеснения/утечки нет.")
                .leakTypes("")
                .combination("bounded_offheap_pool:DirectPoolBoundedFill+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612230106L)
                .param("load_band", "low")
                .param("domain", "offheap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "DirectPoolBoundedFill")
                .param("mechanism", "ExtOffheapBenignMechanisms.DirectPoolBoundedFill")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.58)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.28)
                .param("churnBytes", 47935)
                .param("target_mean_rps", 28.0)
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
                .profile(GrowthProfile.constant())
                .load(28.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.DirectPoolBoundedFill())
                .build();
    }
}
