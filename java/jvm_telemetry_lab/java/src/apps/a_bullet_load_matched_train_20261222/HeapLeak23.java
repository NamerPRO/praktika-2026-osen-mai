package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak23 {
    private HeapLeak23() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_23", "leak", "heap_leak")
                .description("Heap leak ObjectGraphTreeRetention: удержание данных через дерево объектов с payload, растущее без обрезки; рост линейный (равномерный); целевой net retention ~36 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (дерево объектов с payload, растущее без обрезки); суммарный net retention ориентировочно 36 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_linear: net_growth~36MiB_over_1800s (ObjectGraphTreeRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ObjectGraphTreeRetention: дерево объектов с payload, растущее без обрезки; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,object_tree_growth")
                .combination("single_retention_mechanism:ObjectGraphTreeRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220048L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ObjectGraphTreeRetention")
                .param("mechanism", "HeapLeakMechanisms.ObjectGraphTreeRetention")
                .param("load_profile", "accelerated")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.04)
                .param("extra_alloc_mibps_est", 0.0216)
                .param("churn_target_mibps", 3.7184)
                .param("churnBytes", 40615)
                .param("target_mean_rps", 96.0)
                .param("profile_mean_factor", 1.39274)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 36.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.accelerated(0.0004, 1.4))
                .load(68.9288, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ObjectGraphTreeRetention())
                .build();
    }
}
