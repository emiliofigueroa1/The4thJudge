/** Only measured activity. Neither identity, official result nor attempts enter the scoring function. */
final class Performance {
    private Performance() {}

    // Target and position describe the SAME strikes. They remain in the raw round for audit.
    enum Factor {
        significant_landed, other_landed, knockdowns, takedowns_landed, control_seconds, reversals;

        private final int index;
        Factor() {
            String field=name().equals("other_landed") ? "total_landed" : name();
            index=java.util.Arrays.asList(Fight.HEADER.split("\t")).indexOf(field)-9;
            if (index<0) throw new IllegalStateException("Missing scoring column "+field);
        }

        double observation(Fight.Round r,int side) {
            double[] stats=r.forSide(side);
            double count=stats[index];
            if (this==other_landed) count-=stats[significant_landed.index];
            if (count<0) throw new IllegalArgumentException("Negative "+name());
            return count*300.0/r.seconds();
        }
    }

    static final Factor[] FACTORS=Factor.values();
    record Pair(double first,double second) {
        double forSide(int side) { return side==1 ? first : second; }
        int vote() { return Math.abs(first-second)<1e-9 ? 0 : first>second ? 1 : -1; }
    }
    record Breakdown(Pair totals,Pair[] earned) {}

    /** At the reference pace the fighter earns 90% of this factor, with no hard cutoff. */
    static double credit(double pace,double reference) {
        if (!Double.isFinite(reference)||reference<=0||pace<0||!Double.isFinite(pace))
            throw new IllegalArgumentException("Invalid pace or reference");
        return -Math.expm1(-Math.log(10.0)*pace/reference);
    }

    static Pair score(Fight.Round r,Calibration.Scale scale) {
        return breakdown(r,scale).totals();
    }

    static Breakdown breakdown(Fight.Round r,Calibration.Scale scale) {
        Pair[] earned=new Pair[FACTORS.length];
        int available=0;
        for (Factor f:FACTORS) {
            double x=f.observation(r,1), y=f.observation(r,2);
            if (!Double.isFinite(x)||!Double.isFinite(y)) continue;
            int i=f.ordinal(), cents=scale.cents()[i];
            double reference=scale.references()[i];
            earned[i]=new Pair(cents*credit(x,reference),cents*credit(y,reference));
            available+=cents;
        }
        if (available==0) throw new IllegalArgumentException("No comparable measured factors");
        double a=0,b=0;
        for (int i=0;i<earned.length;i++) {
            Pair p=earned[i];
            if (p==null) continue;
            earned[i]=new Pair(100*p.first()/available,100*p.second()/available);
            a+=earned[i].first();
            b+=earned[i].second();
        }
        // Bound floating-point noise in the final sum only.
        return new Breakdown(new Pair(Math.min(100,a),Math.min(100,b)),earned);
    }
}
