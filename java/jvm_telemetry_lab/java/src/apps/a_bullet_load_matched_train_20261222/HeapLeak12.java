package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak12 {
    private HeapLeak12() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_12", "leak", "heap_leak")
                .description("Heap leak StringBuilderRetention: удержание данных через долгоживущая серия StringBuilder-чанков по 64K символов без очистки; рост с задержкой старта задержкой 600 с; целевой net retention ~32 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (долгоживущая серия StringBuilder-чанков по 64K символов без очистки); суммарный net retention ориентировочно 32 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_delayed: net_growth~32MiB_over_1800s (StringBuilderRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("StringBuilderRetention: долгоживущая серия StringBuilder-чанков по 64K символов без очистки; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,string_buffer_growth")
                .combination("single_retention_mechanism:StringBuilderRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220037L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "StringBuilderRetention")
                .param("mechanism", "HeapLeakMechanisms.StringBuilderRetention")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.3)
                .param("extra_alloc_mibps_est", 0.0192)
                .param("churn_target_mibps", 1.9808)
                .param("churnBytes", 38463)
                .param("target_mean_rps", 54.0)
                .param("profile_mean_factor", 1.05)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 32.0)
                .param("chunkMinBytes", 4096)
                .param("chunkMaxBytes", 131072)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 600.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(30.0, 1.5, 300.0))
                .load(51.4286, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.StringBuilderRetention())
                .build();
    }
}
