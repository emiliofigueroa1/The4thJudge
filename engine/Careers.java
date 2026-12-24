import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Pool measured seconds, so a short appearance counts proportionally. */
final class Careers {
    private static final String[] FIELDS=Fight.HEADER.split("\t");
    private static final class Aggregate {
        int bouts;
        long time;
        double weightedScore,accuracyLanded,accuracyAttempted;
        double[] totals=new double[22];
        long[] exposure=new long[22];

        void add(Fight f,int side,double score) {
            bouts++;
            time+=f.total().seconds();
            weightedScore+=score*f.total().seconds();
            for (var round:f.rounds()) {
                double[] values=round.forSide(side);
                for (int i=0;i<values.length;i++) {
                    if (!Double.isFinite(values[i])) continue;
                    totals[i]+=values[i];
                    exposure[i]+=round.seconds();
                }
                if (Double.isFinite(values[4])&&Double.isFinite(values[5])) {
                    accuracyLanded+=values[4];
                    accuracyAttempted+=values[5];
                }
            }
        }
        Object rate(int i,int seconds) {
            return exposure[i]==0 ? "" : totals[i]*seconds/exposure[i];
        }
    }

    private final Map<Ratings.Key,Aggregate> careers=new TreeMap<>();
    private final Map<String,Map<String,List<Double>>> stats=new TreeMap<>();
    void observe(Fight f, Performance.Pair points) {
        for (int side=1;side<=2;side++) {
            String id=side==1?f.a():f.b();
            for (String division : List.of("ALL",f.division())) {
                var key=new Ratings.Key(id,division);
                careers.computeIfAbsent(key,k->new Aggregate()).add(f,side,points.forSide(side));
            }
            var divisionStats=stats.computeIfAbsent(f.division(),k->new TreeMap<>());
            for (Fight.Round round:f.rounds()) {
                if (round.seconds()!=300) continue;
                double[] values=round.forSide(side);
                for (int i=0;i<values.length;i++) {
                    if (Double.isFinite(values[i]))
                        divisionStats.computeIfAbsent(FIELDS[i+9],k->new ArrayList<>()).add(values[i]);
                }
            }
        }
    }

    void write(Main.Tsv output,Main.Tsv distributions) throws IOException {
        for (var row:careers.entrySet()) {
            Aggregate a=row.getValue();
            output.row(row.getKey().id(),row.getKey().division(),a.bouts,a.time,
                a.weightedScore/a.time,a.rate(4,60),
                a.accuracyAttempted>0?a.accuracyLanded/a.accuracyAttempted:"",
                a.rate(8,900),a.rate(0,900),a.rate(3,900));
        }
        for (var division:stats.entrySet()) {
            for (var entry:division.getValue().entrySet()) {
                var sample=entry.getValue();
                sample.sort(null);
                double average=sample.stream().mapToDouble(Double::doubleValue).average().orElseThrow();
                distributions.row(division.getKey(),entry.getKey(),sample.size(),average,
                    Calibration.percentile(sample,.25),Calibration.percentile(sample,.5),
                    Calibration.percentile(sample,.75));
            }
        }
    }
}
