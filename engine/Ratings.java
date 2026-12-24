import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Independent pools, global and by division. No blending or cross-division carry-over. */
final class Ratings {
    static final int MIN_BOUTS=3;
    private static final double START=1500, K=32;
    record Key(String id,String division) implements Comparable<Key> {
        @Override public int compareTo(Key other) {
            int d=division.compareTo(other.division);
            return d==0 ? id.compareTo(other.id) : d;
        }
    }
    private static final class State {
        double rating=START, delta;
        int bouts;
    }
    private record Entry(String fight,Key key,double before) {}
    private final Map<Key,State> pools=new TreeMap<>();

    static double change(double a,double b,String result) {
        if (result.equals("NC")) return 0;
        double actual=switch(result) {
            case "W" -> 1;
            case "L" -> 0;
            case "D" -> 0.5;
            default -> throw new IllegalArgumentException("Unrecognized result "+result);
        };
        double expected=1/(1+Math.pow(10,(b-a)/400));
        return K*(actual-expected);
    }

    void replayDay(List<Fight> day,Main.Tsv log) throws IOException {
        var entries=new ArrayList<Entry>();
        for (Fight fight:day) {
            for (String division:List.of("ALL",fight.division())) {
                Key a=new Key(fight.a(),division), b=new Key(fight.b(),division);
                State left=pools.computeIfAbsent(a,k->new State());
                State right=pools.computeIfAbsent(b,k->new State());
                double delta=change(left.rating,right.rating,fight.result());
                left.delta+=delta;
                right.delta-=delta;
                if (!fight.result().equals("NC")) {
                    left.bouts++;
                    right.bouts++;
                }
                entries.add(new Entry(fight.id(),a,left.rating));
                entries.add(new Entry(fight.id(),b,right.rating));
            }
        }
        for (Entry row:entries) {
            State state=pools.get(row.key());
            state.rating+=state.delta;
            state.delta=0;
            log.row(row.fight(),row.key().id(),row.key().division(),row.before(),state.rating);
        }
    }

    void write(Main.Tsv ratings) throws IOException {
        var keys=new ArrayList<>(pools.keySet());
        keys.sort(Comparator.comparing(Key::division)
            .thenComparingDouble(k->-pools.get(k).rating).thenComparing(Key::id));
        int rank=0;
        String previous="";
        for (Key key:keys) {
            if (!previous.equals(key.division())) {
                rank=0;
                previous=key.division();
            }
            State state=pools.get(key);
            boolean provisional=state.bouts<MIN_BOUTS||key.division().equalsIgnoreCase("Other");
            ratings.row(key.id(),key.division(),state.rating,state.bouts,
                        provisional?1:0,provisional?"":Integer.toString(++rank));
        }
    }
}
