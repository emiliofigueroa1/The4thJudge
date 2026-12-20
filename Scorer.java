import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Scale B. The two fighters share 100 points. No overlap or margin adjustment. */
public final class Scorer {
    public static final List<String> FIELDS = List.of(
        "significantStrikesLanded", "significantStrikesLandedToHead", "totalStrikesLanded",
        "significantStrikesLandedOnGround", "significantStrikesAttemptedOnGround",
        "significantStrikeAccuracyToHead", "totalStrikesAttempted", "significantStrikeAccuracy",
        "totalStrikeAccuracy", "significantStrikesAttempted", "controlTimeSeconds",
        "significantStrikesLandedAtDistance", "significantStrikeAccuracyAtDistance",
        "significantStrikesAttemptedToHead", "significantStrikesLandedToBody",
        "significantStrikesAttemptedInClinch", "significantStrikesAttemptedToBody",
        "takedownsAttempted", "priorDecisionWinRate()", "significantStrikesLandedToLegs",
        "significantStrikesAttemptedAtDistance", "significantStrikesAttemptedToLegs",
        "priorDecisionWinStreak", "priorDecisionWins", "heightCm", "reachCm",
        "priorDecisionLosses", "ageAtFightYears");
    public record Score(double first, double second, String allocations) {}
    private final int[] weights = new int[FIELDS.size()]; // hundredths of a point
    private final int[] rates; // hundredths of a percent

    // Normalize the excess above 45%. Largest remainders make displayed weights sum to 100.
    private Scorer(int[] percentages) {
        rates = percentages.clone();
        long sum = 0;
        List<Integer> order = new ArrayList<>();
        for (int i=0; i<rates.length; i++) {
            if (rates[i]<0 || rates[i]>10000) throw new IllegalArgumentException("Invalid percentage");
            weights[i] = Math.max(0, rates[i]-4500);
            sum += weights[i];
            order.add(i);
        }
        if (sum==0) throw new IllegalArgumentException("No factor exceeds 45%");
        long[] remainder = new long[rates.length];
        int left=10000;
        for (int i : order) {
            long numerator = weights[i]*10000L;
            remainder[i] = numerator % sum;
            weights[i] = (int)(numerator/sum);
            left -= weights[i];
        }
        order.sort(Comparator.comparingLong((Integer i)->remainder[i]).reversed());
        for (int i=0; i<left; i++) weights[order.get(i)]++;
    }

    /** Read the monitor's latest decision-rankings.csv by column name and statistic. */
    public static Scorer load(Path file) throws IOException {
        List<String> lines = Files.readAllLines(file);
        int column = Arrays.asList(lines.get(0).split(",")).indexOf("Higher value win %");
        int[] rates = new int[FIELDS.size()];
        Arrays.fill(rates,-1);
        if (column<0) throw new IOException("Missing percentage column");
        for (String line : lines.subList(1,lines.size())) {
            String[] row = line.split(",");
            int i=FIELDS.indexOf(row[0]);
            if (i<0 || rates[i]!=-1) throw new IOException("Unexpected field "+row[0]);
            rates[i]=new java.math.BigDecimal(row[column]).movePointRight(2).intValueExact();
        }
        return new Scorer(rates);
    }

    private static double[] values(Fighter f) {
        double[] out=new double[FIELDS.size()];
        for(int i=0;i<out.length;i++) {
            String key=FIELDS.get(i);
            try {
                Number n=key.equals("priorDecisionWinRate()") ? Double.valueOf(f.priorDecisionWinRate())
                        : (Number)Fighter.class.getField(key).get(f);
                out[i]=n==null ? Double.NaN : n.doubleValue();
            } catch (ReflectiveOperationException e) { throw new IllegalStateException(key,e); }
        }
        return out;
    }

    public Score score(Fighter first, Fighter second) {
        return score(values(first),values(second));
    }

    // Full database rows can also lack age, height, reach or historical records.
    private static char compare(double a, double b) {
        if (!Double.isFinite(a) || !Double.isFinite(b)) return '?';
        return a==b ? '=' : (a>b ? '1' : '2');
    }
    private Score score(double[] first, double[] second) {
        int units=0; // half-hundredths preserve exact splits of odd weights
        StringBuilder allocation=new StringBuilder();
        for (int i=0;i<weights.length;i++) {
            char pick=compare(first[i],second[i]);
            if (rates[i]<5000 && (pick=='1'||pick=='2')) pick=pick=='1'?'2':'1';
            units+=weights[i]*(pick=='1'?2:pick=='2'?0:1);
            allocation.append(pick);
        }
        return new Score(units/200.0,(20000-units)/200.0,allocation.toString());
    }

    private record Bout(String id, int winner, double[] a, double[] b) {}
    private static double[] readValues(String[] row, int start) {
        double[] result=new double[FIELDS.size()];
        for(int i=0;i<result.length;i++){
            String s=row[start+i];
            result[i]=s.isEmpty()?Double.NaN:Double.parseDouble(s);
        }
        return result;
    }
    /** Batch interface for the local monitor. Input is one TSV row per decision. */
    public static void main(String[] args) throws IOException {
        if (args.length==1 && args[0].equals("--fields")) {
            System.out.println(String.join("\t",FIELDS)); return;
        }
        BufferedReader reader=new BufferedReader(new InputStreamReader(System.in));
        int n=FIELDS.size();
        int[] wins=new int[n], picks=new int[n], ties=new int[n], missing=new int[n], rates=new int[n];
        List<Bout> bouts=new ArrayList<>();
        for(String line;(line=reader.readLine())!=null;) {
            String[] row=line.split("\t",-1);
            if(row.length!=2+2*n) throw new IOException("Wrong column count");
            Bout f=new Bout(row[0],Integer.parseInt(row[1]),readValues(row,2),readValues(row,2+n));
            bouts.add(f);
            if(f.winner==0) continue; // judged draws have no training label
            if(f.winner!=1 && f.winner!=2) throw new IOException("Unknown result");
            for(int i=0;i<n;i++) {
                char c=compare(f.a[i],f.b[i]);
                if(c=='?') missing[i]++;
                else if(c=='=') ties[i]++;
                else {picks[i]++; if(c-'0'==f.winner) wins[i]++;}
            }
        }
        for(int i=0;i<n;i++) {
            if(picks[i]==0) throw new IOException("No comparable decisions for "+FIELDS.get(i));
            rates[i]=(int)Math.round(10000.0*wins[i]/picks[i]);
        }
        Scorer model=new Scorer(rates);
        PrintWriter out=new PrintWriter(System.out);
        for(int i=0;i<n;i++)
            out.println("W\t"+FIELDS.get(i)+"\t"+rates[i]+"\t"+wins[i]+"\t"+picks[i]+"\t"+ties[i]+"\t"+missing[i]+"\t"+model.weights[i]);
        for(Bout f:bouts) {
            Score result=model.score(f.a,f.b);
            out.println("S\t"+f.id+"\t"+result.first+"\t"+result.second+"\t"+result.allocations);
        }
        out.flush();
    }
}
