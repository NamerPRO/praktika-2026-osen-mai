package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak16 {
    private NativeLeak16() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_16", "leak", "native_leak")
                .description("Native leak MappedFileCacheLeak: кэш отображённых temp-файлов (отдельный файл на регион); целевой рост ~48 MiB offheap за 1800 с; профиль двухфазный; драйвер step; страта medium.")
                .expected("Direct/mapped memory растёт примерно на 48 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_two_phase: +48MiB_offheap_over_1800s (MappedFileCacheLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("MappedFileCacheLeak: кэш отображённых temp-файлов (отдельный файл на регион); ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,mapped_file_cache")
                .combination("offheap_retention:MappedFileCacheLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220141L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "MappedFileCacheLeak")
                .param("mechanism", "NativeLeakMechanisms.MappedFileCacheLeak")
                .param("load_profile", "linear")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.36)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.06)
                .param("churnBytes", 27693)
                .param("target_mean_rps", 78.0)
                .param("profile_mean_factor", 1.18264)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 48.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.linear(0.00012))
                .load(65.9541, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.MappedFileCacheLeak())
                .build();
    }
}
