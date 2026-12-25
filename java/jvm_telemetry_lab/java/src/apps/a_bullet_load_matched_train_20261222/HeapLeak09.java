package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak09 {
    private HeapLeak09() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_09", "leak", "heap_leak")
                .description("Heap leak VersionHistoryRetention: удержание данных через история версий документов без ротации; рост ступенчатый (stepwise) ступенями (tranches=8); целевой net retention ~26 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (история версий документов без ротации); суммарный net retention ориентировочно 26 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_stepwise: net_growth~26MiB_over_1800s (VersionHistoryRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("VersionHistoryRetention: история версий документов без ротации; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,version_history")
                .combination("single_retention_mechanism:VersionHistoryRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220034L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "VersionHistoryRetention")
                .param("mechanism", "HeapLeakMechanisms.VersionHistoryRetention")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.0156)
                .param("churn_target_mibps", 2.0244)
                .param("churnBytes", 58965)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 26.0)
                .param("chunkMinBytes", 1024)
                .param("chunkMaxBytes", 49152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 8)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.VersionHistoryRetention())
                .build();
    }
}
