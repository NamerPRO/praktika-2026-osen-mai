package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak11 {
    private NativeLeak11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_11", "leak", "native_leak")
                .description("Native leak DirectBufferMapLeak: HashMap<String,ByteBuffer> прямых буферов без вытеснения; целевой рост ~40 MiB offheap за 1800 с; профиль пилообразная скорость при монотонном накоплении; драйвер step; страта medium.")
                .expected("Direct/mapped memory растёт примерно на 40 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_sawtooth_cumulative: +40MiB_offheap_over_1800s (DirectBufferMapLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectBufferMapLeak: HashMap<String,ByteBuffer> прямых буферов без вытеснения; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_buffer_map")
                .combination("offheap_retention:DirectBufferMapLeak+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220136L)
                .param("load_band", "medium")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectBufferMapLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectBufferMapLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.56)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 2.26)
                .param("churnBytes", 49370)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 40.0)
                .param("chunkMinBytes", 524288)
                .param("chunkMaxBytes", 524288)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "sawtooth_cumulative")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 450.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(48.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectBufferMapLeak())
                .build();
    }
}
