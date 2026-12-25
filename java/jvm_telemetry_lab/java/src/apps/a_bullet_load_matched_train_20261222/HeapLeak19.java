package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak19 {
    private HeapLeak19() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_19", "leak", "heap_leak")
                .description("Heap leak InternerPoolRetention: удержание данных через ручной interner строк в ConcurrentHashMap; рост с задержкой старта задержкой 450 с; целевой net retention ~40 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (ручной interner строк в ConcurrentHashMap); суммарный net retention ориентировочно 40 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_delayed: net_growth~40MiB_over_1800s (InternerPoolRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("InternerPoolRetention: ручной interner строк в ConcurrentHashMap; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,string_interner_growth")
                .combination("single_retention_mechanism:InternerPoolRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220044L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "InternerPoolRetention")
                .param("mechanism", "HeapLeakMechanisms.InternerPoolRetention")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.024)
                .param("churn_target_mibps", 3.676)
                .param("churnBytes", 60228)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 40.0)
                .param("chunkMinBytes", 4096)
                .param("chunkMaxBytes", 131072)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 450.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.InternerPoolRetention())
                .build();
    }
}
