import java.io.File;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Future;

import org.openjdk.jmc.common.IDisplayable;
import org.openjdk.jmc.common.item.IItemCollection;
import org.openjdk.jmc.common.unit.IQuantity;
import org.openjdk.jmc.flightrecorder.JfrLoaderToolkit;
import org.openjdk.jmc.flightrecorder.rules.IRule;
import org.openjdk.jmc.flightrecorder.rules.IResult;
import org.openjdk.jmc.flightrecorder.rules.ResultToolkit;
import org.openjdk.jmc.flightrecorder.rules.RuleRegistry;
import org.openjdk.jmc.flightrecorder.rules.TypedResult;
import org.openjdk.jmc.flightrecorder.rules.util.RulesToolkit;

/**
 * Runs the REAL JDK Mission Control automated analysis (all registered rules,
 * including NA / "too few events") over one or more JFR files, in a single
 * process, and prints one TAB-separated line per rule:
 *
 *   scenario \t ruleId \t severity \t score \t summary
 *
 * Uses the JMC jars on the classpath (Adoptium JMC distribution, plugins/).
 */
public class JmcRules {
    public static void main(String[] args) throws Exception {
        System.out.println("scenario\truleId\tseverity\tscore\tsummary");
        for (String f : args) {
            String scenario = new File(f).getParentFile().getName();
            IItemCollection events = JfrLoaderToolkit.loadEvents(new File(f));
            Map<IRule, Future<IResult>> futures = RulesToolkit.evaluateParallel(RuleRegistry.getRules(), events, null, 0);
            List<Map.Entry<IRule, Future<IResult>>> list = new ArrayList<>(futures.entrySet());
            list.sort(Comparator.comparing(e -> e.getKey().getId()));
            for (Map.Entry<IRule, Future<IResult>> e : list) {
                IResult r;
                try {
                    r = e.getValue().get();
                } catch (Throwable t) {
                    System.out.println(scenario + "\t" + e.getKey().getId() + "\tERROR\t\t" + t);
                    continue;
                }
                if (r == null) {
                    continue;
                }
                IQuantity scoreQ = r.getResult(TypedResult.SCORE);
                String score = scoreQ == null ? "" : scoreQ.displayUsing(IDisplayable.AUTO);
                String summary = ResultToolkit.populateMessage(r, r.getSummary(), false);
                System.out.println(scenario + "\t" + e.getKey().getId() + "\t" + r.getSeverity().name() + "\t"
                        + score + "\t" + summary);
            }
        }
    }
}
