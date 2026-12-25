package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtLegacyHeapLeak06 {
    private ExtLegacyHeapLeak06() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_LEGACY_HEAP_LEAK_EXTRA_06", "leak", "LegacyHeapLeakExtra")
                .description("Legacy heap leak XmlDomNodesRetention (old228 XmlDomNodes): paced-документы (~34 MiB) удерживаются через дочерние DOM-узлы, ссылающиеся на родителя; heap растёт без вытеснения; страта medium.")
                .expected("heapUsed/oldGen растут примерно на 34 MiB удерживаемых DOM-документов и узлов; метаspace/offheap/threadCount стабильны.")
                .expectedGrowthPattern("heap_linear:+34MiB_dom_parent_retention (XmlDomNodesRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост heapUsed/oldGen и сохранение после YoungGC; threads/metaspace/offheap стабильны; retention укажет дочерние узлы и родительский документ.")
                .retentionMechanism("XmlDomNodesRetention: список хранит дочерние DomNode, каждое из которых ссылается на DomDocument с payload; корень-документ не освобождается, пока жив узел.")
                .classificationRationale("Удерживаемые документы достижимы через дочерние узлы, не вытесняются и накапливаются монотонно до конца окна.")
                .leakTypes("heap_retention,dom_node_retention,parent_reference_leak")
                .combination("single_retention_mechanism:XmlDomNodesRetention+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230066L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "XmlDomNodesRetention")
                .param("mechanism", "ExtLegacyHeapLeakMechanisms.XmlDomNodesRetention")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.34)
                .param("extra_alloc_mibps_est", 0.02078)
                .param("churn_target_mibps", 2.01922)
                .param("churnBytes", 58814)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 34.0)
                .param("chunkMinBytes", 1024)
                .param("chunkMaxBytes", 32768)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 450.0))
                .load(36.0, 3.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtLegacyHeapLeakMechanisms.XmlDomNodesRetention())
                .build();
    }
}
