package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak15 {
    private HeapLeak15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_15", "leak", "heap_leak")
                .description("Heap leak ResultSetListRetention: удержание данных через наборы строк результата в батчах без закрытия; рост ступенчатый (stepwise) ступенями (tranches=6); целевой net retention ~38 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (наборы строк результата в батчах без закрытия); суммарный net retention ориентировочно 38 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_stepwise: net_growth~38MiB_over_1800s (ResultSetListRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ResultSetListRetention: наборы строк результата в батчах без закрытия; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,result_set_leak")
                .combination("single_retention_mechanism:ResultSetListRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220040L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ResultSetListRetention")
                .param("mechanism", "HeapLeakMechanisms.ResultSetListRetention")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.6)
                .param("extra_alloc_mibps_est", 0.0228)
                .param("churn_target_mibps", 2.2772)
                .param("churnBytes", 33164)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 38.0)
                .param("chunkMinBytes", 4096)
                .param("chunkMaxBytes", 65536)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(72.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ResultSetListRetention())
                .build();
    }
}
