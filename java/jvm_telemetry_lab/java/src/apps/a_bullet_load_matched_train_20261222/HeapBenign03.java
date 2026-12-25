package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign03 {
    private HeapBenign03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_03", "benign", "heap_benign")
                .description("Heap benign FixedBufferPool: ограниченный по ёмкости/времени механизм; страта нагрузки low.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_gradual_pool_fill_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("FixedBufferPool: фиксированный пул byte[] (borrow-return), заполняемый за первые 120 с и переиспользуемый.")
                .classificationRationale("Ёмкость/время удержания ограничены (poolMiB=48, chunkBytes=256KiB (не humongous); ёмкость пула фиксирована, буферы возвращаются); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:FixedBufferPool+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220003L)
                .param("load_band", "low")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "FixedBufferPool")
                .param("mechanism", "HeapBenignMechanisms.FixedBufferPool")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 1.37333)
                .param("churnBytes", 40001)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("poolMiB", 48.0)
                .param("chunkBytes", 262144)
                .param("poolSize", 192)
                .param("windowSec", 120.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.FixedBufferPool())
                .build();
    }
}
