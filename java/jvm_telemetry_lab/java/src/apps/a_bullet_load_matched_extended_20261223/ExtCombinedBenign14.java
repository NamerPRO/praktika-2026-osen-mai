package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCombinedBenign14 {
    private ExtCombinedBenign14() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_COMBINED_BENIGN_14", "benign", "CombinedBenign")
                .description("Combined benign ConnectionPoolDirectPoolBoundedQueue (offheap;heap): bounded пул соединений (64×64 KiB на старте), bounded direct-пул заполняется до 24 MiB за 300 с и переиспользуется, плюс ArrayBlockingQueue(256) с транзиентными item 2 KiB на запрос; страта high.")
                .expected("directMemoryMiB/directCapacityMiB растут до плато ~24 MiB за 300 с и стабильны; heapUsed/oldGen стабильны (транзиентные item умирают, соединения предвыделены); threadCount/metaspace стабильны.")
                .expectedGrowthPattern("offheap_pool_plateau+heap_bounded_queue_normal (ConnectionPoolDirectPoolBoundedQueue)")
                .expectedMemoryDomain("offheap,heap")
                .expectedDetection("Устойчивого роста не ожидается: direct-память выходит на плато ~24 MiB, очередь ограничена 256, heap стабилен; direct/offheap канал benign; threads стабильны.")
                .retentionMechanism("ConnectionPoolDirectPoolBoundedQueue: соединения и direct-буферы возвращаются в ограниченные пулы; очередь ограничена 256 и вытесняет/отбрасывает элементы; stop() освобождает direct-пул.")
                .classificationRationale("Все структуры имеют жёсткие границы; после заполнения только переиспользование; удержания нет.")
                .leakTypes("")
                .combination("bounded_connection_pool+direct_pool+bounded_queue:ConnectionPoolDirectPoolBoundedQueue+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230134L)
                .param("load_band", "high")
                .param("domain", "offheap;heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "ConnectionPoolDirectPoolBoundedQueue")
                .param("mechanism", "ExtCombinedBenignMechanisms.ConnectionPoolDirectPoolBoundedQueue")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.6)
                .param("extra_alloc_mibps_est", 0.14941)
                .param("churn_target_mibps", 3.15059)
                .param("churnBytes", 45884)
                .param("target_mean_rps", 72.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("poolSize", 64)
                .param("connBufferKiB", 64)
                .param("itemKiB", 2)
                .param("queueCapacity", 256)
                .param("targetMiB", 24.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 2097152)
                .param("windowSec", 300.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.sawtooth(0.001, 450.0))
                .load(72.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCombinedBenignMechanisms.ConnectionPoolDirectPoolBoundedQueue())
                .build();
    }
}
