package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtHeapNegative07 {
    private ExtHeapNegative07() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_HEAP_TRANSIENT_BOUNDED_NEGATIVE_07", "non_leak_transient", "HeapTransientBoundedNegative")
                .description("Heap negative non_leak_transient XmlBillionLaughsBoundedTransient: каждый 64-й запрос симулирует ограниченное разворачивание XML-сущностей с жёстким expansionCap=128 и leafBytes=1024 (пик ~128 KiB), локальные ссылки освобождаются; страта medium.")
                .expected("Короткий пик heap ~128 KiB на событие и немедленное освобождение; expansionCap жёстко ограничивает разворачивание; устойчивого роста heap нет; threads/metaspace/offheap стабильны.")
                .expectedGrowthPattern("transient_heap_spike_bounded_expansion_release (XmlBillionLaughsBoundedTransient)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается отсутствие устойчивого роста: пик ограничен expansionCap и освобождается, OldGen без наклона; метка 0 (non_leak_transient).")
                .retentionMechanism("XmlBillionLaughsBoundedTransient: локальный список листьев и развёрнутая структура ограничены expansionCap и освобождаются после события; вне запроса ссылок нет.")
                .classificationRationale("Пик ограничен жёстким лимитом и живёт только внутри обработки события; накопления нет — не утечка.")
                .leakTypes("")
                .combination("transient_retention:XmlBillionLaughsBoundedTransient+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230142L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "non_leak_transient")
                .param("variant", "XmlBillionLaughsBoundedTransient")
                .param("mechanism", "ExtHeapNegativeMechanisms.XmlBillionLaughsBoundedTransient")
                .param("load_profile", "step")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.46)
                .param("extra_alloc_mibps_est", 0.08203)
                .param("churn_target_mibps", 2.07797)
                .param("churnBytes", 51879)
                .param("target_mean_rps", 42.0)
                .param("profile_mean_factor", 1.09147)
                .param("load_window_offset_sec", 622.0)
                .param("depth", 8)
                .param("leavesPerEvent", 128)
                .param("leafBytes", 1024)
                .param("expansionCap", 128)
                .param("everyNRequests", 64)
                .profile(GrowthProfile.step(0.02, 300.0))
                .load(38.4803, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtHeapNegativeMechanisms.XmlBillionLaughsBoundedTransient())
                .build();
    }
}
