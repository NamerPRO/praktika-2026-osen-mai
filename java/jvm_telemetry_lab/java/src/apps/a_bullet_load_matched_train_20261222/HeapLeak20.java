package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak20 {
    private HeapLeak20() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_20", "leak", "heap_leak")
                .description("Heap leak SubListViewRetention: удержание данных через subList-представления удерживают родительские списки; рост пилообразная скорость при монотонном накоплении; целевой net retention ~48 MiB payload за 1800 с; страта нагрузки high.")
                .expected("Heap used растёт за счёт удерживаемых объектов (subList-представления удерживают родительские списки); суммарный net retention ориентировочно 48 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_sawtooth_cumulative: net_growth~48MiB_over_1800s (SubListViewRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("SubListViewRetention: subList-представления удерживают родительские списки; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,sublist_view_leak")
                .combination("single_retention_mechanism:SubListViewRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220045L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "SubListViewRetention")
                .param("mechanism", "HeapLeakMechanisms.SubListViewRetention")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.6)
                .param("extra_alloc_mibps_est", 0.0288)
                .param("churn_target_mibps", 3.2712)
                .param("churnBytes", 47640)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 48.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 600.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.001, 450.0))
                .load(72.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.SubListViewRetention())
                .build();
    }
}
