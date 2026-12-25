package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak24 {
    private NativeLeak24() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_24", "leak", "native_leak")
                .description("Native leak MappedSegmentHistoryLeak: история отображённых сегментов без вытеснения; целевой рост ~58 MiB offheap за 1800 с; профиль пачками (bursty); драйвер onRequest; страта high.")
                .expected("Direct/mapped memory растёт примерно на 58 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_bursty: +58MiB_offheap_over_1800s (MappedSegmentHistoryLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MappedSegmentHistoryLeak: история отображённых сегментов без вытеснения; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,mapped_segment_history")
                .combination("offheap_retention:MappedSegmentHistoryLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220149L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "MappedSegmentHistoryLeak")
                .param("mechanism", "NativeLeakMechanisms.MappedSegmentHistoryLeak")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.7)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.4)
                .param("churnBytes", 34280)
                .param("target_mean_rps", 104.0)
                .param("profile_mean_factor", 1.0686)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 58.0)
                .param("chunkMinBytes", 2097152)
                .param("chunkMaxBytes", 2097152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 450.0)
                .param("tranches", 6)
                .profile(GrowthProfile.step(0.015, 300.0))
                .load(97.3236, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.MappedSegmentHistoryLeak())
                .build();
    }
}
