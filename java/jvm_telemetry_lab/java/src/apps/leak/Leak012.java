package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * XML DOM Nodes: много узлов на запрос (LEAK_012)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: узел DOM держит родительский Document целиком.</p>
 *
 * <p>Ожидаемое поведение: быстрое накопление узлов и документов</p>
 * <p>Ожидаемые телеметрические признаки: G2: высокая концентрация на классе узлов</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak012 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_012", "leak", "heap_retention")
                .description("XML DOM Nodes: много узлов на запрос")
                .expected("быстрое накопление узлов и документов")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: высокая концентрация на классе узлов")
                .retentionMechanism("узел DOM держит родительский Document целиком")
                .classificationRationale("сохранение Node удерживает всё дерево")
                .leakTypes("XML DOM Nodes")
                .combination("single:XmlDomNodes")
                .param("nodesPerRequest", 200)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(204L)
                .mechanism(Leaks.XmlDomNodes::new)
                .build();
    }
}
