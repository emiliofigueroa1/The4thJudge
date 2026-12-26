import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;

/**
 * Small deterministic contracts for the offline engines. Run with a temporary output directory.
 * These are invented rounds, not training data. Synthetic budgets keep the expected answers
 * independent of the archive release and avoid copying real calibration into the fixtures.
 */
public final class EngineContracts {
  private static int checks;

  private static void check(String name, boolean result) {
    if (!result) throw new AssertionError(name);
    checks++;
  }

  private static boolean close(double a, double b) {
    return Math.abs(a - b) < 1e-8;
  }

  private static final Calibration.Scale SCALE =
      new Calibration.Scale(
          new int[] {4000, 2000, 1000, 1000, 1000, 1000}, new double[] {20, 30, 2, 5, 200, 3});

  private static double[] corner(int hits) {
    var x = new double[22];
    x[4] = x[6] = x[10] = x[16] = hits;
    x[5] = x[7] = x[11] = x[17] = 100;
    return x;
  }

  private static Fight.Round round(int a, int b) {
    return new Fight.Round(300, corner(a), corner(b));
  }

  private static Fight fixture(String id, String method, String result, int a, int b, int seconds) {
    var r = new Fight.Round(seconds, corner(a), corner(b));
    return new Fight(
        id, LocalDate.of(2022, 1, 1), "Flyweight", method, "red", "blue", result, List.of(r), r);
  }

  private static void scoring() {
    var r = round(20, 0);
    var points = Performance.score(r, SCALE);
    check("reference earns ninety percent", close(points.first(), 36));
    check("zero is observed", points.second() == 0);
    check(
        "additional attempts earn nothing",
        close(Performance.score(round(0, 0), SCALE).first(), 0));
    check(
        "corner symmetry", close(points.first(), Performance.score(round(0, 20), SCALE).second()));
    check(
        "half time doubles pace",
        close(Performance.score(new Fight.Round(150, corner(10), corner(0)), SCALE).first(), 36));
    check("round vote respects tolerance", new Performance.Pair(1, 1 + 1e-10).vote() == 0);
    check("close but distinct votes", new Performance.Pair(1, 1 + 1e-7).vote() == -1);
    check("no hard cap at the reference", Performance.score(round(21, 0), SCALE).first() > 36);
    check(
        "diminishing returns",
        Performance.score(round(21, 0), SCALE).first() - 36
            < Performance.score(round(1, 0), SCALE).first());
    r.second()[3] = Double.NaN;
    check("missing time excludes both sides", close(Performance.score(r, SCALE).first(), 40));
    r.second()[3] = 0;
    r.first()[6] += 30;
    check("other strikes exclude significant", close(Performance.score(r, SCALE).first(), 54));
    check("score remains bounded", Performance.score(round(100, 100), SCALE).first() <= 100);
  }

  private static void calibration() {
    var d = fixture("d", "Decision - Split", "W", 20, 5, 300);
    var fin = fixture("f", "KO/TKO", "L", 40, 7, 300);
    var shortRound = fixture("s", "Submission", "W", 95, 2, 100);
    var history = List.of(d, fin, shortRound);
    try {
      new Calibration(history);
      throw new AssertionError("missing reference accepted");
    } catch (IllegalArgumentException expected) {
      check("positive budget needs data", expected.getMessage().contains("other_landed"));
    }
    d.total().first()[6]++; // One measured non-significant strike supplies a positive reference.
    var c = new Calibration(history);
    check("split eligible", d.labelled());
    check("finish has no decision label", !fin.labelled());
    check("majority recognized", fixture("m", "Decision - Majority", "W", 1, 2, 300).decision());
    check(
        "draw excluded from calibration",
        !fixture("t", "Decision - Unanimous", "D", 4, 4, 300).labelled());
    check("full finish included, partial excluded", c.frozen().references()[0] == 40);
    check("empty category reference", c.frozen().references()[2] == 1);
    check("total budget", Arrays.stream(c.frozen().cents()).sum() == 10000);
    check("merged categories contribute once", c.frozen().cents()[0] > 0);
    check("tied columns excluded", c.frozen().cents()[5] == 0);
    check("nearest rank median", Calibration.percentile(List.of(1., 2., 3., 4.), .5) == 2);
    check("nearest rank upper tail", Calibration.percentile(List.of(1., 2., 3.), .999) == 3);
    check("finish uses frozen scale", c.forFight(fin) == c.frozen());
  }

  private static void sensitivity() {
    var r = round(5, 3);
    var sig = Performance.Factor.significant_landed;
    var reduced = Leverage.remove(r, 1, sig, 2, SCALE);
    check("removed exactly two", reduced.vote() == 0);
    check("original untouched", r.first()[4] == 5);
    check("total untouched", r.first()[6] == 5);
    check("opponent unchanged", close(reduced.second(), Performance.score(r, SCALE).second()));
    check("one still leads", Leverage.remove(r, 1, sig, 1, SCALE).vote() == 1);
    check("three flips round", Leverage.remove(r, 1, sig, 3, SCALE).vote() == -1);
    check("round tie counts", Leverage.threshold(r, 1, sig, SCALE, 1, 0, false) == 2);
    check("fight tie counts", Leverage.threshold(r, 1, sig, SCALE, 1, 0, true) == 2);
    check("secure fight", Leverage.threshold(r, 1, sig, SCALE, 1, 2, true) == 0);
    check("blue threshold", Leverage.threshold(round(3, 5), 2, sig, SCALE, -1, 0, true) == 2);
    check(
        "fight may require one extra unit", Leverage.threshold(r, 1, sig, SCALE, 1, 1, true) == 3);
    check(
        "raw count, not pace",
        Leverage.count(new Fight.Round(100, corner(2), corner(5)), 1, sig) == 2);
  }

  private static void interactions() {
    var one = new Interactions.Sample("first", corner(10), corner(20), 16);
    var two = new Interactions.Sample("second", corner(15), corner(10), 12);
    var three = new Interactions.Sample("third", corner(5), corner(6), 8);
    var past = List.of(one, two, three);
    var ref = Interactions.reference(past, "new");
    check("history count", ref.n() == 3);
    check("production", ref.produced() == 10);
    check("absorbed separate", ref.faced() == 12);
    check("attempt mean", ref.attempts() == 100);
    check("pooled accuracy", close(ref.accuracy(), .1));
    check("rematch exclusion", Interactions.reference(past, "first").n() == 2);
    check("sparse baseline hidden", Double.isNaN(Interactions.reference(past, "first").produced()));
    var event = Interactions.Event.takedowns_landed;
    var match = Interactions.compare(past, "new", 10, event);
    check("band endpoints included", match.n() == 3);
    check("range", match.min() == -3 && match.max() == 6);
    check("average response", match.mean() == 2);
    check("band just outside", Interactions.compare(past, "new", 11, event).n() == 2);
    three.against()[8] = 1;
    check("exposure excludes control", Interactions.compare(past, "new", 10, event).n() == 2);
    check(
        "sparse response hidden",
        Double.isNaN(Interactions.compare(past, "new", 10, event).mean()));
  }

  private static void apex() {
    var m = new ApexMonitor.Meta("event", 1, new String[] {"112", "0--"});
    var a = new ApexMonitor.Round(round(1, 0), SCALE);
    var b = new ApexMonitor.Round(round(0, 3), SCALE);
    var even = new ApexMonitor.Round(round(5, 5), SCALE);
    var first = ApexMonitor.evaluate(List.of(a), m, 63);
    check("all six bits", ApexMonitor.FULL == 63);
    check("winner", first.side() == 1);
    check("one strike sensitive", first.sensitive());
    check("two votes", first.agree() == 2);
    check("three cards", first.cards() == 3);
    check("disabled last channel", ApexMonitor.evaluate(List.of(a), m, 0) == null);
    check("remove significant", ApexMonitor.evaluate(List.of(a), m, 62).side() == 0);
    check("tied vote", ApexMonitor.evaluate(List.of(even), m, 63).side() == 0);
    check("round tally", ApexMonitor.evaluate(List.of(a, b), m, 63).side() == 0);
    check("strong lead", !ApexMonitor.evaluate(List.of(b), m, 63).sensitive());
    check("skip absent votes", ApexMonitor.evaluate(List.of(a, b), m, 63).cards() == 4);
    check("majority wins", ApexMonitor.evaluate(List.of(a, b, b), m, 63).side() == 2);
  }

  private static void ratings() {
    check("equal win", Ratings.change(1500, 1500, "W") == 16);
    check("equal loss", Ratings.change(1500, 1500, "L") == -16);
    check("equal draw", Ratings.change(1500, 1500, "D") == 0);
    check("no contest", Ratings.change(1700, 1400, "NC") == 0);
    check(
        "opposite deltas",
        close(Ratings.change(1400, 1550, "W"), -Ratings.change(1550, 1400, "L")));
    check(
        "draw conservation",
        close(Ratings.change(1800, 1550, "D"), -Ratings.change(1550, 1800, "D")));
    check(
        "translation invariant",
        close(Ratings.change(1100, 1300, "W"), Ratings.change(1200, 1400, "W")));
    check("bounded delta", Math.abs(Ratings.change(500, 2500, "W")) <= 32);
    check(
        "division key independent",
        !new Ratings.Key("a", "ALL").equals(new Ratings.Key("a", "Flyweight")));
    check(
        "name order breaks ties",
        new Ratings.Key("a", "ALL").compareTo(new Ratings.Key("b", "ALL")) < 0);
    try {
      Ratings.change(1500, 1500, "");
      throw new AssertionError("unknown result accepted");
    } catch (IllegalArgumentException expected) {
      check("unknown result", true);
    }
  }

  public static void main(String[] args) throws Exception {
    scoring();
    calibration();
    sensitivity();
    interactions();
    apex();
    ratings();
    System.out.println("Java contracts passed: " + checks);
  }
}
