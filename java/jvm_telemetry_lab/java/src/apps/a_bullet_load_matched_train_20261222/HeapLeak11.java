package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapLeak11 {
    private HeapLeak11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_LEAK_11", "leak", "heap_leak")
                .description("Heap leak ByteArrayOutputStreamGrowth: удержание данных через серия незакрываемых ByteArrayOutputStream-чанков по 64 KiB, накапливаемых без reset; рост пачками (bursty) пачками по 45 с каждые 300 с; целевой net retention ~32 MiB payload за 1800 с; страта нагрузки medium.")
                .expected("Heap used растёт за счёт удерживаемых объектов (серия незакрываемых ByteArrayOutputStream-чанков по 64 KiB, накапливаемых без reset); суммарный net retention ориентировочно 32 MiB (+оверхед структур) за 1800 с; метаspace и native стабильны.")
                .expectedGrowthPattern("heap_bursty: net_growth~32MiB_over_1800s (ByteArrayOutputStreamGrowth)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост удерживаемой кучи/Old Gen на фоне естественных YoungGC; метаspace и native без роста.")
                .retentionMechanism("ByteArrayOutputStreamGrowth: серия незакрываемых ByteArrayOutputStream-чанков по 64 KiB, накапливаемых без reset; долгоживущий корень механизма удерживает все накопленные чанки без вытеснения.")
                .classificationRationale("Удерживаемые объекты достижимы из долгоживущего корня, не вытесняются и не очищаются; рост не ограничен проектной ёмкостью и сохраняется до конца окна.")
                .leakTypes("heap_retention,stream_buffer_growth")
                .combination("single_retention_mechanism:ByteArrayOutputStreamGrowth+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220036L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "leak")
                .param("variant", "ByteArrayOutputStreamGrowth")
                .param("mechanism", "HeapLeakMechanisms.ByteArrayOutputStreamGrowth")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.56)
                .param("extra_alloc_mibps_est", 0.0192)
                .param("churn_target_mibps", 2.2408)
                .param("churnBytes", 48951)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 32.0)
                .param("chunkMinBytes", 4096)
                .param("chunkMaxBytes", 131072)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 45.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(48.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapLeakMechanisms.ByteArrayOutputStreamGrowth())
                .build();
    }
}
