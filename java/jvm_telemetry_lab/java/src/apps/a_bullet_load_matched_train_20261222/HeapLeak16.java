package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak16 {
    private HeapLeak16() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_16", "leak", "heap_leak")
                .description("Heap leak ThreadLocalListRetention: удержание данных через ThreadLocal-списки на потоках пула без очистки; рост пачками (bursty) пачками по 30 с каждые 300 с; целевой net retention ~44 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (ThreadLocal-списки на потоках пула без очистки); суммарный net retention ориентировочно 44 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_bursty: net_growth~44MiB_over_1800s (ThreadLocalListRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ThreadLocalListRetention: ThreadLocal-списки на потоках пула без очистки; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,threadlocal_accumulation")
                .combination("single_retention_mechanism:ThreadLocalListRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220041L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ThreadLocalListRetention")
                .param("mechanism", "HeapLeakMechanisms.ThreadLocalListRetention")
                .param("load_profile", "linear")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.36)
                .param("extra_alloc_mibps_est", 0.0264)
                .param("churn_target_mibps", 2.0336)
                .param("churnBytes", 27338)
                .param("target_mean_rps", 78.0)
                .param("profile_mean_factor", 1.18264)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 44.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 30.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.linear(0.00012))
                .load(65.9541, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ThreadLocalListRetention())
                .build();
    }
}
