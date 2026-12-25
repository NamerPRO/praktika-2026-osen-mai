package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak22 {
    private HeapLeak22() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_22", "leak", "heap_leak")
                .description("Heap leak SoftRefStrongBackedRetention: удержание данных через SoftReference-кэш с сильным hot-списком (фактически strong); рост ступенчатый (stepwise) ступенями (tranches=6); целевой net retention ~46 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (SoftReference-кэш с сильным hot-списком (фактически strong)); суммарный net retention ориентировочно 46 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_stepwise: net_growth~46MiB_over_1800s (SoftRefStrongBackedRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("SoftRefStrongBackedRetention: SoftReference-кэш с сильным hot-списком (фактически strong); долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,softref_strong_backing")
                .combination("single_retention_mechanism:SoftRefStrongBackedRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220047L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "SoftRefStrongBackedRetention")
                .param("mechanism", "HeapLeakMechanisms.SoftRefStrongBackedRetention")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.74)
                .param("extra_alloc_mibps_est", 0.0276)
                .param("churn_target_mibps", 3.4124)
                .param("churnBytes", 40661)
                .param("target_mean_rps", 88.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 46.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 131072)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(88.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.SoftRefStrongBackedRetention())
                .build();
    }
}
