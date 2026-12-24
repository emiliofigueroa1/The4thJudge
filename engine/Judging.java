import java.io.IOException;

/** A performance observation is always computed. Only decisions get a published verdict. */
final class Judging {
    private Judging() {}

    static Performance.Pair evaluate(Fight fight,Calibration.Scale scale,
                          Main.Tsv scores,Main.Tsv verdicts) throws IOException {
        var whole=Performance.score(fight.total(),scale);
        if (!fight.decision()) return whole;
        writePair(scores,fight,0,whole);
        int a=0,b=0,even=0,number=0;
        for (Fight.Round r:fight.rounds()) {
            var points=Performance.score(r,scale);
            writePair(scores,fight,++number,points);
            switch (points.vote()) {
                case 1 -> a++;
                case -1 -> b++;
                default -> even++;
            }
        }
        verdicts.row(fight.id(),a,b,even,a==b?0:a>b?1:2);
        return whole;
    }

    private static void writePair(Main.Tsv scores,Fight f,int number,Performance.Pair pair)
            throws IOException {
        scores.row(f.id(),number,1,f.a(),pair.first());
        scores.row(f.id(),number,2,f.b(),pair.second());
    }
}
