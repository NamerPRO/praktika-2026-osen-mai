package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * XML DOM Nodes с периодической нагрузкой (LEAK_013)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: узел DOM держит родительский Document целиком.</p>
 *
 * <p>Ожидаемое поведение: пилообразный рост с общим положительным трендом</p>
 * <p>Ожидаемые телеметрические признаки: G1: тренд на фоне периодичности</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak013 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_013", "leak", "heap_retention")
                .description("XML DOM Nodes с периодической нагрузкой")
                .expected("пилообразный рост с общим положительным трендом")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: тренд на фоне периодичности")
                .retentionMechanism("узел DOM держит родительский Document целиком")
                .classificationRationale("сохранение Node удерживает всё дерево")
                .leakTypes("XML DOM Nodes")
                .combination("single:XmlDomNodes")
                .param("nodesPerRequest", 20)
                .profile(GrowthProfile.periodic(0.5, 90))
                .load(60.0, 4.0)
                .seed(221L)
                .mechanism(Leaks.XmlDomNodes::new)
                .build();
    }
}
