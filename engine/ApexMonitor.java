import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.*;

/** Offline audit of completed decisions. No writes to production scores or approvals. */
public final class ApexMonitor {
    private ApexMonitor() {}
    static final int FULL=(1<<Performance.FACTORS.length)-1;
    static final int DRAWS=10000;
    static final int FIRST_YEAR=2018;
    record Meta(String event, int live, String[] cards) {}
    record Call(int side, boolean sensitive, int agree, int cards) {}

    // Contributions in the live 100-point scale. A subset rescales the available
    // budget equally for both corners. Exclude rounds with no comparable factor.
    static final class Round {
        final double[] diff=new double[6], left=new double[6], right=new double[6];
        final int[] budget=new int[6];
        int available;
        Round(Fight.Round round,Calibration.Scale scale) {
            var scored=Performance.breakdown(round,scale);
            for (var factor: Performance.FACTORS) {
                int i=factor.ordinal();
                var pair=scored.earned()[i];
                if(pair==null) continue;
                available+=(budget[i]=scale.cents()[i]);
                diff[i]=pair.first()-pair.second();
                if(factor==Performance.Factor.control_seconds) continue;
                for(int side=1;side<=2;side++) {
                    if(pair.forSide(side)<=0) continue;
                    double cost=scored.totals().forSide(side)-Leverage.remove(round,side,factor,1,scale).forSide(side);
                    (side==1?left:right)[i]=cost;
                }
            }
        }
        int vote(int mask,int remove) {
            double d=0,loss=0;
            int kept=0;
            for(int i=0;i<6;i++) if((mask&(1<<i))!=0) {
                kept+=budget[i]; d+=diff[i];
                if(remove!=0) loss=Math.max(loss,(remove==1?left:right)[i]);
            }
            if(kept==0) return -2;
            d=(d-remove*loss)*available/kept;
            return Math.abs(d)<1e-9?0:d>0?1:-1;
        }
    }

    static Call evaluate(List<Round> rounds,Meta meta,int mask) {
        int margin=0,lowest=0,highest=0,agree=0,total=0;
        for(int i=0;i<rounds.size();i++) {
            Round r=rounds.get(i);
            int v=r.vote(mask,0);
            if(v == -2) return null;
            margin+=v;
            // At most one unit in one round. Monotonicity makes the largest drop sufficient.
            lowest=Math.min(lowest,r.vote(mask,1)-v);
            highest=Math.max(highest,r.vote(mask,-1)-v);
            if(i<meta.cards.length) for(char c:meta.cards[i].toCharArray()){
                if(c=='-')continue;
                total++;
                if(c-'0'==(v==0?0:v>0?1:2)) agree++;
            }
        }
        boolean fragile=Integer.signum(margin+lowest)!=Integer.signum(margin+highest);
        return new Call(margin==0?0:margin>0?1:2,fragile,agree,total);
    }

    // Paired differences, resampled in whole groups. Preserve observation weighting.
    static final class Sample {
        final Map<String,double[]> groups=new TreeMap<>();
        double sum; int n;
        void add(String group,double gain) {
            double[] row=groups.computeIfAbsent(group,k->new double[2]);
            row[0]+=gain; row[1]++; n++; sum+=gain;
        }
        double[] bounds() {
            if(groups.size()<2) return null;
            var rng=new SplittableRandom(7045123L);
            var rows=groups.values().toArray(double[][]::new);
            double[] gains=new double[DRAWS];
            for(int i=0;i<DRAWS;i++) {
                double score=0,count=0;
                for(int j=0;j<rows.length;j++){
                    var pair=rows[rng.nextInt(rows.length)];
                    score+=pair[0]; count+=pair[1];
                }
                gains[i]=score/count;
            }
            Arrays.sort(gains);
            return new double[]{gains[249],gains[9749]};
        }
        void write(Main.Tsv out,String kind,String key) throws IOException {
            var ci=bounds();
            if(n>0) out.row(kind,key,n,groups.size(),sum/n,ci==null?"":ci[0],ci==null?"":ci[1]);
        }
    }

    static void interactions(Path dir,Main.Tsv intervals,Main.Tsv alerts) throws IOException {
        var fit=new TreeMap<String,DoubleSummaryStatistics>();
        var events=new TreeMap<String,Sample>();
        var fighters=new TreeMap<String,Sample>();
        for(String line:Files.readAllLines(dir.resolve("responses.tsv"))) {
            String[] s=line.split("\t");
            double error=Double.parseDouble(s[4]);
            if(Integer.parseInt(s[0])<2022) {
                fit.computeIfAbsent(s[1],k->new DoubleSummaryStatistics()).accept(error);
            } else if(fit.containsKey(s[1])) {
                double delta=Math.abs(error)-Math.abs(error-fit.get(s[1]).getAverage());
                events.computeIfAbsent(s[1],k->new Sample()).add(s[2],delta);
                fighters.computeIfAbsent(s[1],k->new Sample()).add(s[3],delta);
            }
        }
        int inconclusive=0;
        for(String e:events.keySet()){
            var x=events.get(e); var y=fighters.get(e);
            x.write(intervals,"event",e); y.write(intervals,"fighter",e);
            var a=x.bounds(); var b=y.bounds();
            if(a==null||b==null||a[0]<=0||b[0]<=0) inconclusive++;
            else alerts.row("response-"+e,"response",63,x.n,x.sum/x.n,e);
        }
        if(inconclusive>0) alerts.row("evidence","evidence",63,inconclusive,events.size(),"hold");
    }

    public static void main(String[] args) throws IOException {
        var fights=Fight.read(Path.of(args[0]));
        var live=new Calibration(fights);
        var dir=Path.of(args[1]);
        var info=new HashMap<String,Meta>();
        for(String line:Files.readAllLines(dir.resolve("meta.tsv"))) {
            String[] row=line.split("\t",-1);
            info.put(row[0],new Meta(row[1],Integer.parseInt(row[2]),row[3].split(";")));
        }
        Sample[] paired=new Sample[FULL+1];
        for(int mask=1;mask<=FULL;mask++)paired[mask]=new Sample();
        int[] changed=new int[FULL+1];
        int sensitive=0, decisions=0;
        var annual=new HashMap<Integer,Calibration.Scale>();
        try(var results=new Main.Tsv(dir,"calls","phase mask fight_id side baseline sensitive matched cards");
            var intervals=new Main.Tsv(dir,"intervals","kind item n clusters gain low high");
            var alerts=new Main.Tsv(dir,"alerts","id kind mask n delta detail")) {
            for(Fight f:fights) {
                if(!f.decision())continue;
                Meta m=Objects.requireNonNull(info.get(f.id()));
                decisions++;
                int year=f.day().getYear();
                int official=f.result().equals("W")?1:f.result().equals("L")?2:0;
                for(String phase:List.of("archive","forward")){
                    boolean forward=phase.equals("forward");
                    if(forward&&year<FIRST_YEAR) continue;
                    var scale=forward?annual.computeIfAbsent(year,k->new Calibration(fights,
                        LocalDate.of(k,1,1)).frozen()):live.forFight(f);
                    var rounds=f.rounds().stream().map(r->new Round(r,scale)).toList();
                    var base=evaluate(rounds,m,FULL);
                    if(base==null||(!forward&&base.side!=m.live)) throw new IOException("Baseline mismatch "+f.id());
                    if(!forward&&base.sensitive) sensitive++;
                    for(int mask=1;mask<=FULL;mask++) {
                        var c=mask==FULL?base:evaluate(rounds,m,mask);
                        if(c==null) continue;
                        results.row(phase,mask,f.id(),c.side,base.side,c.sensitive?1:0,c.agree,c.cards);
                        if(forward) paired[mask].add(m.event,(c.side==official?100:0)-(base.side==official?100:0));
                        else if(c.side!=base.side) changed[mask]++;
                    }
                }
            }
            if(sensitive>0)alerts.row("sensitivity","sensitivity",FULL,sensitive,decisions,"single");
            for(int mask=1;mask<=FULL;mask++){
                var s=paired[mask];
                s.write(intervals,"configuration",Integer.toString(mask));
                if(s.n==0||mask==FULL) continue;
                double gain=s.sum/s.n;
                if(Integer.bitCount(mask)==5&&changed[mask]>0) {
                    alerts.row("omit-"+mask,"omit",mask,changed[mask],gain,
                        Performance.FACTORS[Integer.numberOfTrailingZeros(FULL^mask)]);
                }
                if(gain>0) {
                    var ci=s.bounds();
                    if(ci!=null&&ci[0]>0)alerts.row("candidate-"+mask,"candidate",mask,s.n,gain,"exploratory");
                }
            }
            interactions(dir,intervals,alerts);
        }
    }
}
