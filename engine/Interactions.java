import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Retrospective observations only. Never reads winners, judges, ratings or model weights. */
final class Interactions {
  static final int MIN_HISTORY = 3;
  static final int BAND = 5;
  static final int LAND = column("significant_landed"), ATTEMPT = column("significant_attempted");

  static int column(String name) {
    int index = List.of(Fight.HEADER.split("\t")).indexOf(name) - 9;
    if (index < 0) throw new IllegalArgumentException(name);
    return index;
  }

  // Thresholds are simple analysis choices, not estimates of damage.
  enum Event {
    knockdowns(1),
    takedowns_landed(1),
    control_seconds(60),
    head_landed(10),
    body_landed(5),
    leg_landed(5),
    reversals(1);
    final int threshold, index;

    Event(int threshold) {
      this.threshold = threshold;
      index = column(name());
    }
  }

  record Key(String fighter, String division, int round) {}

  record Sample(String rival, double[] own, double[] against, double next) {
    double change() {
      return next - own[LAND];
    }
  }

  record Reference(int n, double produced, double faced, double attempts, double accuracy) {}

  record Matched(int n, double mean, double min, double max) {}

  private final Map<Key, List<Sample>> history = new HashMap<>();

  static Reference reference(List<Sample> past, String rival) {
    int n = 0;
    double landed = 0, faced = 0, attempts = 0;
    for (Sample s : past) {
      if (s.rival.equals(rival)
          || !Double.isFinite(s.own[LAND])
          || !Double.isFinite(s.against[LAND])) continue;
      n++;
      landed += s.own[LAND];
      faced += s.against[LAND];
      attempts += s.own[ATTEMPT];
    }
    if (n < MIN_HISTORY) return new Reference(n, Double.NaN, Double.NaN, Double.NaN, Double.NaN);
    return new Reference(
        n, landed / n, faced / n, attempts / n, attempts > 0 ? landed / attempts : Double.NaN);
  }

  static Matched compare(List<Sample> past, String rival, double start, Event event) {
    var changes =
        past.stream()
            .filter(
                s ->
                    !s.rival.equals(rival)
                        && s.against[event.index] < event.threshold
                        && Math.abs(s.own[LAND] - start) <= BAND
                        && Double.isFinite(s.next))
            .mapToDouble(Sample::change)
            .summaryStatistics();
    int n = (int) changes.getCount();
    return n < MIN_HISTORY
        ? new Matched(n, Double.NaN, Double.NaN, Double.NaN)
        : new Matched(n, changes.getAverage(), changes.getMin(), changes.getMax());
  }

  private static Object value(double x) {
    return Double.isFinite(x) ? x : "";
  }

  void day(List<Fight> fights, Main.Tsv contexts, Main.Tsv responses) throws IOException {
    // Buffer an entire date before admitting any of its observations into history.
    var pending = new HashMap<Key, List<Sample>>();
    for (Fight f : fights) {
      if (f.division().equals("Other")) continue;
      for (int i = 0; i < f.rounds().size(); i++) {
        Fight.Round round = f.rounds().get(i);
        if (round.seconds() != 300) continue;
        Fight.Round next = i + 1 < f.rounds().size() ? f.rounds().get(i + 1) : null;
        for (int side = 1; side <= 2; side++) {
          String fighter = side == 1 ? f.a() : f.b(), rival = side == 1 ? f.b() : f.a();
          Key key = new Key(fighter, f.division(), i + 1);
          var prior = history.getOrDefault(key, List.of());
          Sample current =
              new Sample(
                  rival,
                  round.forSide(side),
                  round.forSide(3 - side),
                  next != null && next.seconds() == 300 ? next.forSide(side)[LAND] : Double.NaN);
          pending.computeIfAbsent(key, k -> new ArrayList<>()).add(current);
          var ref = reference(prior, rival);
          double attempts = current.own[ATTEMPT], landed = current.own[LAND];
          // Symmetric product decomposition of landed = attempts * accuracy.
          double accuracy = attempts > 0 ? landed / attempts : Double.NaN;
          double volume = (attempts - ref.attempts) * (accuracy + ref.accuracy) / 2;
          double conversion = (accuracy - ref.accuracy) * (attempts + ref.attempts) / 2;
          contexts.row(
              f.id(),
              i + 1,
              side,
              ref.n,
              value(ref.produced),
              value(ref.faced),
              value(volume),
              value(conversion));
          if (!Double.isFinite(current.change())) continue;
          for (Event e : Event.values()) {
            if (!(current.against[e.index] >= e.threshold)) continue;
            var match = compare(prior, rival, landed, e);
            responses.row(
                f.id(),
                i + 1,
                side,
                e,
                e.threshold,
                current.against[e.index],
                landed,
                current.next,
                match.n,
                value(match.mean),
                value(match.min),
                value(match.max));
          }
        }
      }
    }
    pending.forEach(
        (key, rows) -> history.computeIfAbsent(key, k -> new ArrayList<>()).addAll(rows));
  }
}
