package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign13 {
    private HeapBenign13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_13", "benign", "heap_benign")
                .description("Heap benign ThreadLocalScratchRemoved: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_threadlocal_set_use_remove_stable")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("ThreadLocalScratchRemoved: ThreadLocal-буфер на запрос с обязательным remove() в finally.")
                .classificationRationale("Ёмкость/время удержания ограничены (scratchBytes=2048; ThreadLocal.remove() вызывается на каждом запросе, удержания нет); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:ThreadLocalScratchRemoved+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220013L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "ThreadLocalScratchRemoved")
                .param("mechanism", "HeapBenignMechanisms.ThreadLocalScratchRemoved")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.11719)
                .param("churn_target_mibps", 2.08281)
                .param("churnBytes", 36400)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("scratchBytes", 2048)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.ThreadLocalScratchRemoved())
                .build();
    }
}
