package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak23 {
    private NativeLeak23() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_23", "leak", "native_leak")
                .description("Native leak DirectBatchCacheLeak: батчи прямых буферов (сериализованные payload) без вытеснения; целевой рост ~26 MiB offheap за 1800 с; профиль линейный (равномерный); драйвер onRequest; страта high.")
                .expected("Direct/mapped memory растёт примерно на 26 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_linear: +26MiB_offheap_over_1800s (DirectBatchCacheLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectBatchCacheLeak: батчи прямых буферов (сериализованные payload) без вытеснения; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_batch_cache")
                .combination("offheap_retention:DirectBatchCacheLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220148L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectBatchCacheLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectBatchCacheLeak")
                .param("load_profile", "accelerated")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.04)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.74)
                .param("churnBytes", 40851)
                .param("target_mean_rps", 96.0)
                .param("profile_mean_factor", 1.39274)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 26.0)
                .param("chunkMinBytes", 262144)
                .param("chunkMaxBytes", 262144)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.accelerated(0.0004, 1.4))
                .load(68.9288, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectBatchCacheLeak())
                .build();
    }
}
