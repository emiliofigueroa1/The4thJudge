import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Scale B.1. Each fighter earns up to 100 points independently. */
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

    public static final List<String> EXPANDED = java.util.stream.Stream.concat(
        FIELDS.stream(), java.util.stream.Stream.of("knockdowns", "takedownsLanded",
        "submissionAttempts", "reversals", "takedownAccuracy", "opponentAttackFailureRate")).toList();
    public static final List<String> ROUNDS = EXPANDED.stream().filter(k -> !k.startsWith("prior")
        && !Set.of("ageAtFightYears","heightCm","reachCm").contains(k)).toList();

    private static List<String> fields(int n) {
        if (n == FIELDS.size()) return FIELDS;
        if (n == EXPANDED.size()) return EXPANDED;
        if (n == ROUNDS.size()) return ROUNDS;
        throw new IllegalArgumentException("Unknown scoring model size: " + n);
    }

    public record Score(double first, double second, double[] firstPoints, double[] secondPoints) {}
    public record Factor(double points, double low, double high, boolean lowerPreferred) {
        public Factor {
            if (!Double.isFinite(points) || points<0 || points>100 ||
                !Double.isFinite(low) || !Double.isFinite(high) || high<=low)
                throw new IllegalArgumentException("Invalid linear scale");
        }

        public double earned(double value) {
            if (!Double.isFinite(value)) return 0.0;
            double fraction = Math.min(1, Math.max(0, (value-low)/(high-low)));
            return points * (lowerPreferred ? 1-fraction : fraction);
        }
    }

    private final Factor[] factors;
    private final List<String> names;

    public Scorer(Factor[] factors) {
        this.factors = factors.clone();
        names = fields(factors.length);
        double sum = Arrays.stream(factors).mapToDouble(Factor::points).sum();
        if (Math.abs(sum-100)>1e-8)
            throw new IllegalArgumentException("Expected factors worth 100 points");
    }

    public static Scorer load(Path file) throws IOException {
        List<String> lines=Files.readAllLines(file);
        List<String> header=Arrays.asList(lines.get(0).split(","));
        List<String> keys = fields(lines.size()-1);
        Factor[] scale=new Factor[keys.size()];
        for (String line:lines.subList(1,lines.size())) {
            String[] row=line.split(",");
            int i=keys.indexOf(row[0]);
            if (i<0 || scale[i]!=null) throw new IOException("Invalid factor "+row[0]);
            scale[i]=new Factor(Double.parseDouble(row[header.indexOf("Points")]),
                Double.parseDouble(row[header.indexOf("Low")]),Double.parseDouble(row[header.indexOf("High")]),
                row[header.indexOf("Preferred")].equals("Lower"));
        }
        if (Arrays.asList(scale).contains(null)) throw new IOException("Incomplete model");
        return new Scorer(scale);
    }

    private double[] values(Fighter f) {
        double[] out=new double[names.size()];
        for(int i=0;i<out.length;i++) {
            String key=names.get(i);
            try {
                Number n=key.equals("priorDecisionWinRate()") ? Double.valueOf(f.priorDecisionWinRate())
                        : (Number)Fighter.class.getField(key).get(f);
                out[i]=n==null ? Double.NaN : n.doubleValue();
            } catch (ReflectiveOperationException e) { throw new IllegalStateException(key,e); }
        }
        return out;
    }

    /** Counts in Fighter describe one fight. Convert them to per-15-minute rates. */
    public double[] breakdown(Fighter fighter, double seconds) {
        if (!(seconds>0) || !Double.isFinite(seconds)) throw new IllegalArgumentException("Invalid time");
        double[] row=values(fighter);
        for (int i=0;i<row.length;i++) {
            String k=names.get(i);
            if (k.contains("Landed") || k.contains("Attempted") || Set.of("controlTimeSeconds","knockdowns","submissionAttempts","reversals").contains(k))
                row[i]*=900.0/seconds;
        }
        return breakdown(row);
    }

    public Score score(Fighter a, Fighter b) { return score(a,b,900); }

    public Score score(Fighter a, Fighter b, double seconds) {
        double[] x=breakdown(a,seconds), y=breakdown(b,seconds);
        return new Score(total(x),total(y),x,y);
    }

    public static double total(double[] points) {
        return Math.min(100,Arrays.stream(points).sum());
    }

    // Database and predictor inputs are normalized before reaching this entry point.
    public double[] breakdown(double[] values) {
        if (values.length!=factors.length) throw new IllegalArgumentException("Wrong field count");
        double[] points=new double[factors.length];
        for (int i=0;i<points.length;i++) points[i]=factors[i].earned(values[i]);
        return points;
    }

    /** Stream models and independent fighter rows so one JVM can replay the entire archive. */
    public static void main(String[] args) throws IOException {
        if (args.length==1 && args[0].equals("--fields")) {
            System.out.println(String.join("\t",FIELDS)); return;
        }
        if (args.length==1 && args[0].equals("--expanded")) {
            System.out.println(String.join("\t",EXPANDED));
            System.out.println(String.join("\t",ROUNDS)); return;
        }
        Map<String,Scorer> models=new HashMap<>();
        var reader=new BufferedReader(new InputStreamReader(System.in));
        var out=new PrintWriter(System.out);

        for (String line;(line=reader.readLine())!=null;) {
            String[] row=line.split("\t",-1);
            if (row[0].equals("model")) {
                int n=fields((row.length-2)/4).size();
                if (row.length!=2+4*n) throw new IOException("Invalid model");
                Factor[] factors=new Factor[n];
                for (int i=0;i<n;i++){
                    int k=2+4*i;
                    factors[i]=new Factor(Double.parseDouble(row[k]),Double.parseDouble(row[k+1]),
                        Double.parseDouble(row[k+2]),row[k+3].equals("Lower"));
                }
                models.put(row[1],new Scorer(factors));
                continue;
            }
            int n=models.get(row[1]).names.size();
            if (row.length!=n+2) throw new IOException("Invalid row");
            double[] values=new double[n];
            for(int i=0;i<n;i++) values[i]=row[2+i].isEmpty()?Double.NaN:Double.parseDouble(row[2+i]);
            double[] points=models.get(row[1]).breakdown(values);
            out.println(total(points)+(row[0].equals("detail")?"\t"+Arrays.toString(points):""));
        }
        out.flush();
    }
}
