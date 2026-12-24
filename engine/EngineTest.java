import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

/** No libraries, sample data, accounts or network required. Run with java -cp ... EngineTest. */
public final class EngineTest {
    private EngineTest() {}
    private static void check(boolean ok,String context) {
        if (!ok) throw new AssertionError(context);
    }
    private static void near(double x,double expected) {
        check(Math.abs(x-expected)<1e-8,x+" != "+expected);
    }

    private static Fight bout(String id,String date,String division,String method,String outcome,
                              int seconds,int sigA,int sigB) {
        double[] a=new double[22],b=new double[22];
        a[4]=a[6]=a[10]=a[16]=sigA;
        b[4]=b[6]=b[10]=b[16]=sigB;
        for (double[] x:List.of(a,b)) x[5]=x[7]=x[11]=x[17]=30;
        var round=new Fight.Round(seconds,a,b);
        return new Fight(id,LocalDate.parse(date),division,method,"one","two",outcome,List.of(round),round);
    }

    private static void verifyScores() {
        var sample=bout("a","2024-01-01","Lightweight","Decision - Split","W",300,20,4);
        Fight.Round r=sample.total();
        near(Performance.Factor.significant_landed.observation(r,1),60);
        check(Performance.FACTORS.length==12,"All twelve recorded outcomes are candidates");
        int[] cents=new int[Performance.FACTORS.length];
        cents[Performance.Factor.significant_landed.ordinal()]=5000;
        cents[Performance.Factor.control_seconds.ordinal()]=5000;
        double[] caps=new double[cents.length];
        Arrays.fill(caps,1);
        caps[Performance.Factor.significant_landed.ordinal()]=50;
        var scale=new Calibration.Scale(cents,caps);
        near(Performance.score(r,scale).first(),50); // Recorded zero keeps the factor.
        r.second()[3]=Double.NaN; // Missing on either side removes the factor for both.
        var score=Performance.score(r,scale);
        near(score.first(),100);
        near(score.second(),24);
        var swapped=Performance.score(new Fight.Round(300,r.second(),r.first()),scale);
        near(swapped.first(),score.second());
        near(swapped.second(),score.first());
        check(new Performance.Pair(35,35).vote()==0,"A tied round stays tied");
        r.second()[3]=0;

        var labelled=bout("old","2023-01-01","Lightweight","Decision - Split","W",300,20,4);
        var changed=bout("old","2023-01-01","Lightweight","Decision - Split","L",300,20,4);
        var earlier=bout("prior","2022-02-02","Lightweight","Decision - Unanimous","W",300,12,4);
        var mixed=bout("mixed","2022-02-03","Lightweight","Decision - Unanimous","W",300,20,4);
        mixed.total().first()[0]=1;
        var left=new Calibration(List.of(labelled,earlier,mixed));
        var right=new Calibration(List.of(changed,earlier,mixed));
        var before=left.forFight(labelled);
        var after=right.forFight(changed);
        check(Arrays.equals(before.cents(),after.cents()),"Own label must be excluded");
        check(Arrays.stream(before.cents()).sum()==10000,"Exactly 100 points");
        var later=new Calibration(List.of(labelled,earlier,mixed,sample));
        check(Arrays.equals(left.forFight(sample).cents(),later.forFight(sample).cents()),
            "Later fights must not change calibration");
        for (int i: new int[]{1,5,7,9,11,13,15,17,19,21}) earlier.total().second()[i]+=100;
        var extraMisses=new Calibration(List.of(labelled,earlier,mixed)).forFight(sample);
        check(Arrays.equals(left.forFight(sample).cents(),extraMisses.cents())
            && Arrays.equals(left.forFight(sample).caps(),extraMisses.caps()),
            "Misses cannot affect historical weights or caps");
        near(Ratings.change(1500,1500,"W"),16);
        near(Ratings.change(1500,1500,"D"),0);
        near(Ratings.change(1400,1600,"NC"),0);
        near(Ratings.change(1550,1320,"W")+Ratings.change(1320,1550,"L"),0);
    }

    private static void verifySelection() {
        int[] weights=Calibration.points(new int[]{0,4499,4500,5000,6000});
        check(Arrays.equals(weights,new int[]{0,0,0,2500,7500}),"Linear excess over 45 percent");
        int[] crowded=new int[18];
        Arrays.fill(crowded,5500);
        crowded[0]=5000;
        crowded[17]=6500;
        int[] selected=Calibration.points(crowded);
        check(selected[0]==0 && selected[16]==0 && selected[17]>selected[1],
            "Top 16 by historical rate with stable ties");
        check(Arrays.stream(selected).filter(v->v>0).count()==16 && Arrays.stream(selected).sum()==10000,
            "Maximum of 16 factors and exactly 100 points");
    }

    private static void verifyAttempts() {
        int[] cents={1183,1157,1145,1144,914,887,863,781,634,591,469,232};
        double[] caps={200,31,77.4,207,1.95,6,622,91,25,28.8,26,1.28};
        var scale=new Calibration.Scale(cents,caps);
        double[] a=new double[22], b=new double[22];
        var r=new Fight.Round(300,a,b);
        a[9]=15;
        near(Performance.score(r,scale).first(),0);
        near(Performance.score(r,scale).second(),0);
        a[8]=1;
        near(Performance.score(r,scale).first(),4.435);
        a[8]=2;
        near(Performance.score(r,scale).first(),8.87);
        a[8]=10;
        near(Performance.score(r,scale).first(),8.87);
        a[8]=0;
        a[18]=1; // One significant strike in the clinch, isolating this input.
        near(Performance.score(r,scale).first(),6.34*3/25);
        a[18]=0;
        a[14]=1;
        near(Performance.score(r,scale).first(),4.69*3/26);
        a[14]=0;
        a[2]=1; // One reversal in five minutes hits the cap.
        near(Performance.score(r,scale).first(),2.32);
        b[4]=b[5]=b[6]=b[7]=b[10]=b[11]=b[16]=b[17]=8;
        var base=Performance.score(r,scale);
        for (double[] side:List.of(a,b)) {
            for (int i:new int[]{1,5,7,9,11,13,15,17,19,21}) {
                side[i]+=1000000;
                check(base.equals(Performance.score(r,scale)),"Attempt affected score at column "+i);
                side[i]=Double.NaN;
                check(base.equals(Performance.score(r,scale)),"Missing attempt affected score at column "+i);
            }
        }
        Arrays.fill(a,1000);
        near(Performance.score(r,scale).first(),100);
    }

    private static void verifyHistory(Path dir) throws Exception {
        var first=bout("a","2023-01-01","Lightweight","KO/TKO","W",300,20,4);
        var second=bout("b","2023-01-01","Lightweight","KO/TKO","W",150,5,2);
        var third=bout("c","2023-01-02","Lightweight","KO/TKO","W",150,5,2);
        var fourth=bout("d","2023-01-03","Welterweight","KO/TKO","L",300,0,5);
        var nc=bout("e","2023-01-04","Welterweight","Overturned","NC",300,0,5);
        var ratings=new Ratings();
        try(var log=new Main.Tsv(dir,"log","fight fighter division before after");
            var board=new Main.Tsv(dir,"board","fighter division rating bouts provisional rank")) {
            ratings.replayDay(List.of(first,second),log);
            for (Fight x:List.of(third,fourth,nc)) ratings.replayDay(List.of(x),log);
            ratings.write(board);
        }
        var history=Files.readAllLines(dir.resolve("log.tsv"));
        check(history.contains("b\tone\tALL\t1500.0\t1532.0"),"Equal start-of-day ratings");
        var board=Files.readAllLines(dir.resolve("board.tsv"));
        check(board.contains("one\tWelterweight\t1484.0\t1\t1\t"),
                "No cross-division carryover or rank from a single appearance");
        check(board.stream().anyMatch(s->s.startsWith("one\tLightweight\t")&&s.endsWith("\t3\t0\t1")),
                "Rated bout minimum");
        var careers=new Careers();
        careers.observe(first,new Performance.Pair(60,20));
        careers.observe(second,new Performance.Pair(30,10));
        careers.observe(fourth,new Performance.Pair(10,20));
        try (var out=new Main.Tsv(dir,"careers","career");
             var dist=new Main.Tsv(dir,"dist","distributions")) {
            careers.write(out,dist);
        }
        var row=Files.readAllLines(dir.resolve("careers.tsv")).stream()
            .filter(s->s.startsWith("one\tLightweight\t")).findFirst().orElseThrow().split("\t");
        near(Double.parseDouble(row[4]),50);
        near(Double.parseDouble(row[5]),25.0*60/450);
        near(Double.parseDouble(row[6]),25.0/60);
        check(Files.readAllLines(dir.resolve("dist.tsv")).stream().anyMatch(
            s->s.startsWith("Lightweight\tsignificant_landed\t2\t12.0\t4.0\t4.0\t20.0")),
            "Distribution includes complete 300s rounds only");
    }

    public static void main(String[] args) throws Exception {
        verifyScores();
        verifySelection();
        verifyAttempts();
        Path dir=Files.createTempDirectory("judge-synthetic-");
        try {
            verifyHistory(dir);
        } finally {
            try (var files=Files.walk(dir)) {
                for (Path file:files.sorted(Comparator.reverseOrder()).toList()) Files.delete(file);
            }
        }
        System.out.println("Java scoring, calibration, ratings and career checks passed.");
    }
}
