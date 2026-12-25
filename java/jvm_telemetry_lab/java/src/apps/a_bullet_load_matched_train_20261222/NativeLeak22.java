package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak22 {
    private NativeLeak22() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_22", "leak", "native_leak")
                .description("Native leak MappedFileRegionLeak: MappedByteBuffer-регионы temp-файла (PRIVATE) с касанием страниц; целевой рост ~66 MiB offheap за 1800 с; профиль линейный (равномерный); драйвер step; страта high.")
                .expected("Direct/mapped memory растёт примерно на 66 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_linear: +66MiB_offheap_over_1800s (MappedFileRegionLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MappedFileRegionLeak: MappedByteBuffer-регионы temp-файла (PRIVATE) с касанием страниц; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,mapped_buffer_leak")
                .combination("offheap_retention:MappedFileRegionLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220147L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "MappedFileRegionLeak")
                .param("mechanism", "NativeLeakMechanisms.MappedFileRegionLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.74)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.44)
                .param("churnBytes", 40990)
                .param("target_mean_rps", 88.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 66.0)
                .param("chunkMinBytes", 4194304)
                .param("chunkMaxBytes", 4194304)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(88.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.MappedFileRegionLeak())
                .build();
    }
}
