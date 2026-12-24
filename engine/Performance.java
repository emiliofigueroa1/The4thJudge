/** Scorer inputs are observations only. No outcome, name, corner or judge enters here. */
final class Performance {
    private Performance() {}

    // Each factor maps to a measured count or duration, never an attempt or a ratio.
    // Resolve by name so changing the raw feed order cannot quietly score a miss.
    enum Factor {
        significant_landed, ground_landed, head_landed, total_landed,
        knockdowns, takedowns_landed, control_seconds, distance_landed,
        clinch_landed, body_landed, leg_landed, reversals;

        private final int index;
        Factor() {
            index=java.util.Arrays.asList(Fight.HEADER.split("\t")).indexOf(name())-9;
            if (index<0) throw new IllegalStateException("Missing scoring column "+name());
        }

        double observation(Fight.Round r, int side) {
            return r.forSide(side)[index]*900.0/r.seconds();
        }
    }

    static final Factor[] FACTORS = Factor.values();
    record Pair(double first, double second) {
        double forSide(int side) { return side==1 ? first : second; }
        int vote() { return Math.abs(first-second)<1e-9 ? 0 : first>second ? 1 : -1; }
    }

    static Pair score(Fight.Round r, Calibration.Scale scale) {
        double a=0,b=0;
        int available=0;
        for (Factor f : FACTORS) {
            double x=f.observation(r,1), y=f.observation(r,2);
            if (!Double.isFinite(x) || !Double.isFinite(y)) continue;
            int i=f.ordinal();
            int cents=scale.cents()[i];
            double cap=scale.caps()[i];
            a+=cents*Math.min(1,x/cap);
            b+=cents*Math.min(1,y/cap);
            available+=cents;
        }
        if (available==0) throw new IllegalArgumentException("No comparable measured factors");
        return new Pair(100*a/available,100*b/available);
    }
}
