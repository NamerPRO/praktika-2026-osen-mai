package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak25 {
    private NativeLeak25() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_25", "leak", "native_leak")
                .description("Native leak DirectBufferListLeak: список ByteBuffer.allocateDirect с касанием страниц (без освобождения); целевой рост ~72 MiB offheap за 1800 с; профиль пачками (bursty); драйвер onRequest; страта high.")
                .expected("Direct/mapped memory растёт примерно на 72 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_bursty: +72MiB_offheap_over_1800s (DirectBufferListLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectBufferListLeak: список ByteBuffer.allocateDirect с касанием страниц (без освобождения); ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_buffer_leak")
                .combination("offheap_retention:DirectBufferListLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220150L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectBufferListLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectBufferListLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.86)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.56)
                .param("churnBytes", 33330)
                .param("target_mean_rps", 112.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 72.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "bursty")
                .param("delaySec", 0.0)
                .param("burstSec", 45.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(112.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectBufferListLeak())
                .build();
    }
}
