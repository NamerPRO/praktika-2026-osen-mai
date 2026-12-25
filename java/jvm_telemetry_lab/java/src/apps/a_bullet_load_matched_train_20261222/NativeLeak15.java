package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak15 {
    private NativeLeak15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_15", "leak", "native_leak")
                .description("Native leak MappedSegmentHistoryLeak: история отображённых сегментов без вытеснения; целевой рост ~24 MiB offheap за 1800 с; профиль линейный (равномерный); драйвер onRequest; страта medium.")
                .expected("Direct/mapped memory растёт примерно на 24 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_linear: +24MiB_offheap_over_1800s (MappedSegmentHistoryLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MappedSegmentHistoryLeak: история отображённых сегментов без вытеснения; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,mapped_segment_history")
                .combination("offheap_retention:MappedSegmentHistoryLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220140L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "MappedSegmentHistoryLeak")
                .param("mechanism", "NativeLeakMechanisms.MappedSegmentHistoryLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.6)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.3)
                .param("churnBytes", 33496)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 24.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(72.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.MappedSegmentHistoryLeak())
                .build();
    }
}
