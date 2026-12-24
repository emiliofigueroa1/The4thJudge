import java.io.IOException;

/** A performance observation is always computed. Only decisions get a published verdict. */
final class Judging {
    private Judging() {}

    static Performance.Pair evaluate(Fight fight,Calibration.Scale scale,
                          Main.Tsv scores,Main.Tsv verdicts,Main.Tsv credits) throws IOException {
        var whole=Performance.score(fight.total(),scale);
        if (!fight.decision()) return whole;
        writePair(scores,fight,0,whole);
        int a=0,b=0,even=0,number=0;
        for (Fight.Round r:fight.rounds()) {
            var result=Performance.breakdown(r,scale);
            var points=result.totals();
            writePair(scores,fight,++number,points);
            for (Performance.Factor factor:Performance.FACTORS) {
                var earned=result.earned()[factor.ordinal()];
                if (earned==null) continue;
                for (int side=1;side<=2;side++)
                    credits.row(fight.id(),number,side,factor,earned.forSide(side));
            }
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
