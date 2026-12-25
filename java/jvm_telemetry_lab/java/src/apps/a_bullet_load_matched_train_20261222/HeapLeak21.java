package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak21 {
    private HeapLeak21() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_21", "leak", "heap_leak")
                .description("Heap leak ChunkedBufferPoolLeak: удержание данных через пул буферов: взятые буферы не возвращаются; рост опережающий в начале, продолжающийся до конца; целевой net retention ~32 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (пул буферов: взятые буферы не возвращаются); суммарный net retention ориентировочно 32 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_front_loaded: net_growth~32MiB_over_1800s (ChunkedBufferPoolLeak)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ChunkedBufferPoolLeak: пул буферов: взятые буферы не возвращаются; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,pool_checkout_leak")
                .combination("single_retention_mechanism:ChunkedBufferPoolLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220046L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ChunkedBufferPoolLeak")
                .param("mechanism", "HeapLeakMechanisms.ChunkedBufferPoolLeak")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.0192)
                .param("churn_target_mibps", 3.5808)
                .param("churnBytes", 46934)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 32.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 131072)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "front_loaded")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ChunkedBufferPoolLeak())
                .build();
    }
}
