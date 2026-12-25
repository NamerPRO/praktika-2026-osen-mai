package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak14 {
    private HeapLeak14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_14", "leak", "heap_leak")
                .description("Heap leak ListenerRegistryRetention: удержание данных через реестр слушателей, захватывающих payload и не отписываемых; рост линейный (равномерный); целевой net retention ~30 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (реестр слушателей, захватывающих payload и не отписываемых); суммарный net retention ориентировочно 30 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_linear: net_growth~30MiB_over_1800s (ListenerRegistryRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ListenerRegistryRetention: реестр слушателей, захватывающих payload и не отписываемых; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,listener_registry")
                .combination("single_retention_mechanism:ListenerRegistryRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220039L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ListenerRegistryRetention")
                .param("mechanism", "HeapLeakMechanisms.ListenerRegistryRetention")
                .param("load_profile", "delayed")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.4)
                .param("extra_alloc_mibps_est", 0.018)
                .param("churn_target_mibps", 2.082)
                .param("churnBytes", 33078)
                .param("target_mean_rps", 66.0)
                .param("profile_mean_factor", 1.22528)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 30.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.delayed(800.0, 1.25))
                .load(53.8653, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ListenerRegistryRetention())
                .build();
    }
}
