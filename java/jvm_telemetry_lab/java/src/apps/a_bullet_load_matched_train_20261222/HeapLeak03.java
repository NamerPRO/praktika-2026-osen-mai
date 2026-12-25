package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak03 {
    private HeapLeak03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_03", "leak", "heap_leak")
                .description("Heap leak LinkedHashMapRetention: удержание данных через LinkedHashMap в insertion-order без вытеснения; рост ступенчатый (stepwise) ступенями (tranches=6); целевой net retention ~30 MiB payload за 1800 с; страта нагрузки low.")
                .expected("Heap used растёт за счёт удерживаемых объектов (LinkedHashMap в insertion-order без вытеснения); суммарный net retention ориентировочно 30 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_stepwise: net_growth~30MiB_over_1800s (LinkedHashMapRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("LinkedHashMapRetention: LinkedHashMap в insertion-order без вытеснения; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,cache_without_eviction")
                .combination("single_retention_mechanism:LinkedHashMapRetention+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220028L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "LinkedHashMapRetention")
                .param("mechanism", "HeapLeakMechanisms.LinkedHashMapRetention")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.018)
                .param("churn_target_mibps", 1.382)
                .param("churnBytes", 40254)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 30.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 65536)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.LinkedHashMapRetention())
                .build();
    }
}
