package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak19 {
    private NativeLeak19() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_19", "leak", "native_leak")
                .description("Native leak DirectBufferListLeak: список ByteBuffer.allocateDirect с касанием страниц (без освобождения); целевой рост ~30 MiB offheap за 1800 с; профиль опережающий в начале, продолжающийся до конца; драйвер onRequest; страта high.")
                .expected("Direct/mapped memory растёт примерно на 30 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_front_loaded: +30MiB_offheap_over_1800s (DirectBufferListLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectBufferListLeak: список ByteBuffer.allocateDirect с касанием страниц (без освобождения); ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_buffer_leak")
                .combination("offheap_retention:DirectBufferListLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220144L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectBufferListLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectBufferListLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.7)
                .param("churnBytes", 60621)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 30.0)
                .param("chunkMinBytes", 262144)
                .param("chunkMaxBytes", 262144)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "front_loaded")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectBufferListLeak())
                .build();
    }
}
