package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak01 {
    private HeapLeak01() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_01", "leak", "heap_leak")
                .description("Heap leak ArrayListRetention: удержание данных через ArrayList<byte[]>; рост линейный (равномерный); целевой net retention ~36 MiB payload за 1800 с; страта нагрузки low.")
                .expected("Heap used растёт за счёт удерживаемых объектов (ArrayList<byte[]>); суммарный net retention ориентировочно 36 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_linear: net_growth~36MiB_over_1800s (ArrayListRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ArrayListRetention: ArrayList<byte[]>; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,unbounded_collection")
                .combination("single_retention_mechanism:ArrayListRetention+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220026L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ArrayListRetention")
                .param("mechanism", "HeapLeakMechanisms.ArrayListRetention")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.58)
                .param("extra_alloc_mibps_est", 0.0216)
                .param("churn_target_mibps", 1.2584)
                .param("churnBytes", 47126)
                .param("target_mean_rps", 28.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 36.0)
                .param("chunkMinBytes", 1024)
                .param("chunkMaxBytes", 49152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(28.0, 2.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ArrayListRetention())
                .build();
    }
}
