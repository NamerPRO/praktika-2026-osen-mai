package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * XML DOM Nodes: узлы удерживают весь Document (LEAK_011)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: узел DOM держит родительский Document целиком.</p>
 *
 * <p>Ожидаемое поведение: каждый узел держит документ 400 КиБ, удержание быстро растёт</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: узлы DOM как кандидаты</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak011 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_011", "leak", "heap_retention")
                .description("XML DOM Nodes: узлы удерживают весь Document")
                .expected("каждый узел держит документ 400 КиБ, удержание быстро растёт")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: узлы DOM как кандидаты")
                .retentionMechanism("узел DOM держит родительский Document целиком")
                .classificationRationale("сохранение Node удерживает всё дерево")
                .leakTypes("XML DOM Nodes")
                .combination("single:XmlDomNodes")
                .param("nodesPerRequest", 50)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(187L)
                .mechanism(Leaks.XmlDomNodes::new)
                .build();
    }
}
