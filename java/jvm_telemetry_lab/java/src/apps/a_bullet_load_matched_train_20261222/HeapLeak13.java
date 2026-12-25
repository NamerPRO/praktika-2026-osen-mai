package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak13 {
    private HeapLeak13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_13", "leak", "heap_leak")
                .description("Heap leak EventLogListRetention: удержание данных через журнал событий с payload в ArrayList; рост пилообразная скорость при монотонном накоплении; целевой net retention ~42 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (журнал событий с payload в ArrayList); суммарный net retention ориентировочно 42 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_sawtooth_cumulative: net_growth~42MiB_over_1800s (EventLogListRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("EventLogListRetention: журнал событий с payload в ArrayList; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,event_log_growth")
                .combination("single_retention_mechanism:EventLogListRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220038L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "EventLogListRetention")
                .param("mechanism", "HeapLeakMechanisms.EventLogListRetention")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.0252)
                .param("churn_target_mibps", 2.1748)
                .param("churnBytes", 38007)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 42.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 450.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.EventLogListRetention())
                .build();
    }
}
