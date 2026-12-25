package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak17 {
    private NativeLeak17() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_17", "leak", "native_leak")
                .description("Native leak HybridDirectMappedLeak: чередование прямых и отображённых буферов без освобождения; целевой рост ~68 MiB offheap за 1800 с; профиль линейный (равномерный); драйвер onRequest; страта high.")
                .expected("Direct/mapped memory растёт примерно на 68 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_linear: +68MiB_offheap_over_1800s (HybridDirectMappedLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("HybridDirectMappedLeak: чередование прямых и отображённых буферов без освобождения; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_mapped_hybrid")
                .combination("offheap_retention:HybridDirectMappedLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220142L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "HybridDirectMappedLeak")
                .param("mechanism", "NativeLeakMechanisms.HybridDirectMappedLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.66)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.36)
                .param("churnBytes", 73400)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 68.0)
                .param("chunkMinBytes", 2097152)
                .param("chunkMaxBytes", 2097152)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 600.0))
                .load(48.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.HybridDirectMappedLeak())
                .build();
    }
}
