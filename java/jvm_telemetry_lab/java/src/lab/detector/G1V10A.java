package lab.detector;

/**
 * Production adapter for v10-A: strict Full-only selection + duration-normalized
 * score. The actual series selection and S_ref are computed by
 * {@link G1FullOnly}; this class adds the shared G1 diagnostics and the
 * exposure/verdict-eligibility contract from V10-A-INTEGRATION-SPEC.md.
 *
 * <p>It never touches the frozen v9 {@link G1#compute} path.</p>
 */
public final class G1V10A {

    private G1V10A() {
    }

    public static G1.Result compute(Bundle b, Params p, Warmup.Result warm) {
        G1FullOnly.Result f = G1FullOnly.compute(b, p, warm);

        G1.Result r = new G1.Result();
        r.g1Mode = "V10A";
        r.scoreBasis = "REF_1800";
        r.seriesPriority = 1;
        r.seriesType = "MAJOR_HEAP";
        r.nGc = f.n;
        r.tObs = f.tObs;
        r.bH = f.bH;
        r.hMaxR = f.hMaxR;
        r.deltaHMin = f.deltaHMin;
        r.deltaHatH = f.deltaHatObs;
        r.deltaHatRef = f.deltaHatRef;
        r.eG1Ref = f.eRef;
        r.sG1Ref = f.sRef;
        r.selected = f.selected;
        r.qCollapsed = f.collapsed;
        r.qDiscordant = f.discordant;
        r.labels.addAll(f.labels);

        // Observed-window score (v9 formula) is kept for diagnostics only.
        double denom = p.gamma * f.hMaxR - f.deltaHMin;
        if (!Double.isNaN(f.bH) && !Double.isNaN(f.deltaHatObs) && denom > 0) {
            r.eG1 = f.deltaHatObs / denom;
            double a = p.sNormA;
            r.sG1v2 = r.eG1 / Math.sqrt(a * a + r.eG1 * r.eG1);
        }
        r.sG1Obs = r.sG1v2;
        r.verdictScore = f.sRef;
        r.sG1 = f.sRef;
        r.sG1VerdictDriver = f.sRef;

        // Status = whether a slope is computable; exposure is separate.
        if (f.n < 3) {
            r.status = "INSUFFICIENT";
        } else if (f.n >= p.nMinValid && f.tObs >= p.tObsMin) {
            r.status = "VALID";
        } else {
            r.status = "DEGRADED";
            if (f.n >= 3 && f.n <= 4) {
                r.labels.add("DEGRADED_FEW_POINTS");
            }
            if (f.tObs < p.tObsMin) {
                r.shortObs = true;
                r.labels.add("SHORT_OBS");
            }
        }

        r.extrapolationFactor = f.tObs > 0 ? p.tDurFix / f.tObs : Double.NaN;
        if (f.n < 3 || f.tObs <= 0) {
            r.exposureStatus = "INVALID";
            r.exposureReason = "NO_SERIES";
        } else if (f.n < p.nMinValid || f.tObs < p.tObsMin) {
            r.exposureStatus = "INVALID";
            r.exposureReason = f.n < p.nMinValid ? "FEW_POINTS" : "SHORT_OBS";
        } else if (f.tObs < p.tObsValidMin) {
            r.exposureStatus = "MARGINAL";
            r.exposureReason = "EXTRAPOLATION_GT_1_5X";
        } else {
            r.exposureStatus = "VALID";
        }
        r.verdictEligible = "VALID".equals(r.status)
                && "VALID".equals(r.exposureStatus);

        G1.computeDiagnostics(r, b, p, warm);
        updateTrendUncertainty(r, p);
        return r;
    }

    private static void updateTrendUncertainty(G1.Result r, Params p) {
        if (r.qState == null || "INSUFFICIENT_FOR_INFERENCE".equals(r.qState)
                || Double.isNaN(r.sRefLo) || Double.isNaN(r.sRefHi)) {
            r.trendUncertainty = "UNKNOWN";
            r.trendUncertaintyReason = "CI_UNAVAILABLE";
            return;
        }
        if (r.ciAutocorrSuspect) {
            r.trendUncertainty = "HIGH";
            r.trendUncertaintyReason = "CI_AUTOCORR_SUSPECT";
            return;
        }
        if (r.sRefLo < p.tTrigger && r.sG1Ref >= p.tTrigger) {
            r.trendUncertainty = "HIGH";
            r.trendUncertaintyReason = "LOWER_BOUND_BELOW_TRIGGER";
            return;
        }
        if (r.sRefLo >= p.tTrigger) {
            r.trendUncertainty = "LOW";
            r.trendUncertaintyReason = null;
            return;
        }
        r.trendUncertainty = "MEDIUM";
        r.trendUncertaintyReason = null;
    }
}
