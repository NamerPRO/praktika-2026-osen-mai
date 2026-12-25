package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak05 {
    private HeapLeak05() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_05", "leak", "heap_leak")
                .description("Heap leak ArrayDequeRetention: удержание данных через ArrayDeque<byte[]> без ограничения глубины; рост пилообразная скорость при монотонном накоплении; целевой net retention ~28 MiB payload за 1800 с; страта нагрузки low.")
                .expected("Heap used растёт за счёт удерживаемых объектов (ArrayDeque<byte[]> без ограничения глубины); суммарный net retention ориентировочно 28 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_sawtooth_cumulative: net_growth~28MiB_over_1800s (ArrayDequeRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ArrayDequeRetention: ArrayDeque<byte[]> без ограничения глубины; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,unbounded_queue")
                .combination("single_retention_mechanism:ArrayDequeRetention+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220030L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ArrayDequeRetention")
                .param("mechanism", "HeapLeakMechanisms.ArrayDequeRetention")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.66)
                .param("extra_alloc_mibps_est", 0.0168)
                .param("churn_target_mibps", 1.3432)
                .param("churnBytes", 31299)
                .param("target_mean_rps", 45.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 28.0)
                .param("chunkMinBytes", 1024)
                .param("chunkMaxBytes", 49152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0012, 300.0))
                .load(45.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ArrayDequeRetention())
                .build();
    }
}
