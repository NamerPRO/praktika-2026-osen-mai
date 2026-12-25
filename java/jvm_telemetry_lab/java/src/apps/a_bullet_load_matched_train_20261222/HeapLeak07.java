package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak07 {
    private HeapLeak07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_07", "leak", "heap_leak")
                .description("Heap leak TreeMapRetention: удержание данных через TreeMap<Long,byte[]> — индексированный журнал без TTL; рост линейный (равномерный); целевой net retention ~34 MiB payload за 1800 с; страта нагрузки low.")
                .expected("Heap used растёт за счёт удерживаемых объектов (TreeMap<Long,byte[]> — индексированный журнал без TTL); суммарный net retention ориентировочно 34 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_linear: net_growth~34MiB_over_1800s (TreeMapRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("TreeMapRetention: TreeMap<Long,byte[]> — индексированный журнал без TTL; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,unbounded_index")
                .combination("single_retention_mechanism:TreeMapRetention+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220032L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "TreeMapRetention")
                .param("mechanism", "HeapLeakMechanisms.TreeMapRetention")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.68)
                .param("extra_alloc_mibps_est", 0.0204)
                .param("churn_target_mibps", 1.3596)
                .param("churnBytes", 25921)
                .param("target_mean_rps", 55.0)
                .param("profile_mean_factor", 1.23067)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 34.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 131072)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.rampThenPlateau(1200.0, 1.25, 0.0))
                .load(44.6912, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.TreeMapRetention())
                .build();
    }
}
