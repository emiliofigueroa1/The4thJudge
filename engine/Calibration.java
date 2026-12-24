import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.IntStream;

/** Historical support for measured outcomes, including reversals and control time. */
final class Calibration {
    static final LocalDate CUTOFF=LocalDate.of(2024,1,1);
    private static final int N=Performance.FACTORS.length;
    private static final int FLOOR_BPS=4500;
    private static final int MAX_FACTORS=16;
    private final int[] wins=new int[N], comparisons=new int[N];
    private final double[] caps=new double[N];
    private final Scale baseline;
    record Scale(int[] cents,double[] caps) {}

    Calibration(List<Fight> history) {
        List<List<Double>> samples=new ArrayList<>();
        for (int i=0;i<N;i++) samples.add(new ArrayList<>());
        for (Fight fight : history) {
            if (!fight.day().isBefore(CUTOFF)) continue;
            if (fight.labelled()) update(fight,1,wins,comparisons);
            if (fight.total().seconds()<300) continue;
            for (Performance.Factor f: Performance.FACTORS) {
                for (int side=1;side<=2;side++) {
                    double value=f.observation(fight.total(),side);
                    if (Double.isFinite(value)) samples.get(f.ordinal()).add(value);
                }
            }
        }
        for (Performance.Factor f: Performance.FACTORS) {
            int i=f.ordinal();
            List<Double> values=samples.get(i);
            values.sort(null);
            if (values.isEmpty()) throw new IllegalArgumentException("Missing calibration values for "+f);
            boolean strikes=(f==Performance.Factor.significant_landed || f==Performance.Factor.total_landed);
            double cap=percentile(values,strikes?0.99:0.95);
            if (strikes) cap=Math.max(200,cap);
            if (cap==0) cap=values.get(values.size()-1);
            caps[i]=cap>0 ? cap : 1;
        }
        baseline=scale(wins,comparisons);
    }

    static double percentile(List<Double> sorted,double q) {
        return sorted.get((int)Math.ceil(q*sorted.size())-1);
    }

    private static void update(Fight fight,int delta,int[] w,int[] n) {
        for (Performance.Factor f:Performance.FACTORS) {
            double a=f.observation(fight.total(),1), b=f.observation(fight.total(),2);
            if (!Double.isFinite(a)||!Double.isFinite(b)||a==b) continue;
            int i=f.ordinal();
            n[i]+=delta;
            if ((a>b)==fight.result().equals("W")) w[i]+=delta;
        }
    }

    // Percent to two decimal places, round half to even.
    static int basisPoints(int w,int n) {
        return n==0 ? 0 : (int)Math.rint(10000.0*w/n);
    }
    private Scale scale(int[] w,int[] n) {
        int[] rates=new int[N];
        for (int i=0;i<N;i++) rates[i]=basisPoints(w[i],n[i]);
        return new Scale(points(rates),caps);
    }

    // Apply the cutoff and limit after excluding the current fight's label.
    // A rate of exactly 45% has zero excess under the linear weighting rule.
    static int[] points(int[] rates) {
        int[] raw=new int[rates.length];
        IntStream.range(0,rates.length).filter(i->rates[i]>=FLOOR_BPS).boxed()
            .sorted(Comparator.<Integer>comparingInt(i->rates[i]).reversed())
            .limit(MAX_FACTORS).forEach(i->raw[i]=rates[i]-FLOOR_BPS);
        // Allocate all 100 points once. Stable ordering breaks equal remainders.
        final int budget=10000;
        int[] units=new int[raw.length];
        int sum=Arrays.stream(raw).sum();
        if (sum==0) throw new IllegalArgumentException("Insufficient historical comparisons");
        for (int i=0;i<raw.length;i++) units[i]=raw[i]*budget/sum;
        int[] order=IntStream.range(0,raw.length).boxed()
            .sorted(Comparator.<Integer>comparingInt(i->raw[i]*budget%sum).reversed())
            .mapToInt(i->i).toArray();
        int extra=budget-Arrays.stream(units).sum();
        for (int i=0;i<extra;i++) units[order[i]]++;
        return units;
    }

    Scale forFight(Fight f) {
        if (!f.day().isBefore(CUTOFF)||!f.labelled()) return baseline;
        int[] w=wins.clone(), n=comparisons.clone();
        update(f,-1,w,n); // Retrospective labels exclude this particular decision.
        return scale(w,n);
    }

    void write(Main.Tsv file) throws java.io.IOException {
        for (Performance.Factor f:Performance.FACTORS) {
            int i=f.ordinal();
            file.row(f,wins[i],comparisons[i],basisPoints(wins[i],comparisons[i])/100.0,
                baseline.cents()[i]/100.0,caps[i]);
        }
    }
}
