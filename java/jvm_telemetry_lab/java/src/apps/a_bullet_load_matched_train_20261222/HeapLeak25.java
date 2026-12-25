package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak25 {
    private HeapLeak25() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_25", "leak", "heap_leak")
                .description("Heap leak StaticAccumulatorRetention: удержание данных через статический накопитель byte[] (static root); рост пачками (bursty) пачками по 45 с каждые 300 с; целевой net retention ~50 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (статический накопитель byte[] (static root)); суммарный net retention ориентировочно 50 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_bursty: net_growth~50MiB_over_1800s (StaticAccumulatorRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("StaticAccumulatorRetention: статический накопитель byte[] (static root); долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,static_collection")
                .combination("single_retention_mechanism:StaticAccumulatorRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220050L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "StaticAccumulatorRetention")
                .param("mechanism", "HeapLeakMechanisms.StaticAccumulatorRetention")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.86)
                .param("extra_alloc_mibps_est", 0.03)
                .param("churn_target_mibps", 3.53)
                .param("churnBytes", 33049)
                .param("target_mean_rps", 112.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 50.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 49152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 45.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(112.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.StaticAccumulatorRetention())
                .build();
    }
}
