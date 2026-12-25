package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak02 {
    private HeapLeak02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_02", "leak", "heap_leak")
                .description("Heap leak HashMapRetention: удержание данных через HashMap<String,byte[]> с уникальными ключами; рост с задержкой старта задержкой 300 с; целевой net retention ~44 MiB payload за 1800 с; страта нагрузки low.")
                .expected("Heap used растёт за счёт удерживаемых объектов (HashMap<String,byte[]> с уникальными ключами); суммарный net retention ориентировочно 44 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_delayed: net_growth~44MiB_over_1800s (HashMapRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("HashMapRetention: HashMap<String,byte[]> с уникальными ключами; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,unbounded_map")
                .combination("single_retention_mechanism:HashMapRetention+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220027L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "HashMapRetention")
                .param("mechanism", "HeapLeakMechanisms.HashMapRetention")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.0264)
                .param("churn_target_mibps", 1.3136)
                .param("churnBytes", 43044)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 44.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.HashMapRetention())
                .build();
    }
}
