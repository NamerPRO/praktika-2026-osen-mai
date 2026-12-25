package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak02 {
    private NativeLeak02() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_02", "leak", "native_leak")
                .description("Native leak DirectBufferMapLeak: HashMap<String,ByteBuffer> прямых буферов без вытеснения; целевой рост ~60 MiB offheap за 1800 с; профиль с задержкой старта; драйвер step; страта low.")
                .expected("Direct/mapped memory растёт примерно на 60 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_delayed: +60MiB_offheap_over_1800s (DirectBufferMapLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectBufferMapLeak: HashMap<String,ByteBuffer> прямых буферов без вытеснения; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_buffer_map")
                .combination("offheap_retention:DirectBufferMapLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220127L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectBufferMapLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectBufferMapLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.64)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.34)
                .param("churnBytes", 43909)
                .param("target_mean_rps", 32.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 60.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 300.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.25, 600.0))
                .load(32.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectBufferMapLeak())
                .build();
    }
}
