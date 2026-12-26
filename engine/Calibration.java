import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.IntStream;

/** Historical support for measured outcomes, including reversals and control time. */
final class Calibration {
  static final LocalDate CUTOFF = LocalDate.of(2024, 1, 1);
  // Preserve the existing allocation and leave-one-out policy. These twelve
  // historical comparisons fund six categories, never twelve round awards.
  private static final String[] SOURCES = {
    "significant_landed", "ground_landed", "head_landed", "total_landed",
    "knockdowns", "takedowns_landed", "control_seconds", "distance_landed",
    "clinch_landed", "body_landed", "leg_landed", "reversals"
  };
  private static final int[] COLUMNS =
      Arrays.stream(SOURCES)
          .mapToInt(
              name -> {
                int index = Arrays.asList(Fight.HEADER.split("\t")).indexOf(name) - 9;
                if (index < 0) throw new IllegalStateException("Missing budget source " + name);
                return index;
              })
          .toArray();

  static Performance.Factor category(String name) {
    return switch (name) {
      case "head_landed",
              "body_landed",
              "leg_landed",
              "distance_landed",
              "clinch_landed",
              "ground_landed" ->
          Performance.Factor.significant_landed;
      case "total_landed" -> Performance.Factor.other_landed;
      default -> Performance.Factor.valueOf(name);
    };
  }

  private static final int N = Performance.FACTORS.length;
  private static final int FLOOR_BPS = 4500;
  private static final int MAX_FACTORS = 16;
  private final int[] wins = new int[SOURCES.length], comparisons = new int[SOURCES.length];
  private final int[] positiveRounds = new int[N];
  private final double[] references = new double[N];
  private final Scale baseline;

  record Scale(int[] cents, double[] references) {}

  Calibration(List<Fight> history) {
    this(history, CUTOFF);
  }

  // The Apex refits from scratch before each test year. No test labels enter this scale.
  Scale frozen() {
    return baseline;
  }

  Calibration(List<Fight> history, LocalDate before) {
    List<List<Double>> samples = new ArrayList<>();
    for (int i = 0; i < N; i++) samples.add(new ArrayList<>());
    for (Fight fight : history) {
      if (!fight.day().isBefore(before)) continue;
      if (fight.labelled()) update(fight, 1, wins, comparisons);
      // Sample only complete five-minute rounds, including earlier rounds of finishes.
      for (Fight.Round round : fight.rounds()) {
        if (round.seconds() != 300) continue;
        for (Performance.Factor f : Performance.FACTORS) {
          for (int side = 1; side <= 2; side++) {
            double value = f.observation(round, side);
            if (Double.isFinite(value) && value > 0) samples.get(f.ordinal()).add(value);
          }
        }
      }
    }
    for (Performance.Factor f : Performance.FACTORS) {
      int i = f.ordinal();
      List<Double> values = samples.get(i);
      values.sort(null);
      positiveRounds[i] = values.size();
      references[i] = values.isEmpty() ? 1 : percentile(values, 0.999);
    }
    baseline = scale(wins, comparisons);
  }

  static double percentile(List<Double> sorted, double q) {
    return sorted.get((int) Math.ceil(q * sorted.size()) - 1);
  }

  private static void update(Fight fight, int delta, int[] w, int[] n) {
    for (int i = 0; i < SOURCES.length; i++) {
      int column = COLUMNS[i];
      double a = fight.total().first()[column], b = fight.total().second()[column];
      if (!Double.isFinite(a) || !Double.isFinite(b) || a == b) continue;
      n[i] += delta;
      if ((a > b) == fight.result().equals("W")) w[i] += delta;
    }
  }

  // Percent to two decimal places, round half to even.
  static int basisPoints(int w, int n) {
    return n == 0 ? 0 : (int) Math.rint(10000.0 * w / n);
  }

  private static int[] allocations(int[] w, int[] n) {
    int[] rates = new int[SOURCES.length];
    for (int i = 0; i < rates.length; i++) rates[i] = basisPoints(w[i], n[i]);
    return points(rates);
  }

  private Scale scale(int[] w, int[] n) {
    int[] budgets = new int[N], units = allocations(w, n);
    for (int i = 0; i < units.length; i++) budgets[category(SOURCES[i]).ordinal()] += units[i];
    for (Performance.Factor f : Performance.FACTORS)
      if (positiveRounds[f.ordinal()] == 0 && budgets[f.ordinal()] > 0)
        throw new IllegalArgumentException("Missing five-minute reference for " + f);
    return new Scale(budgets, references);
  }

  // Apply the cutoff and limit after excluding the current fight's label.
  // A rate of exactly 45% has zero excess under the linear weighting rule.
  static int[] points(int[] rates) {
    int[] raw = new int[rates.length];
    IntStream.range(0, rates.length)
        .filter(i -> rates[i] >= FLOOR_BPS)
        .boxed()
        .sorted(Comparator.<Integer>comparingInt(i -> rates[i]).reversed())
        .limit(MAX_FACTORS)
        .forEach(i -> raw[i] = rates[i] - FLOOR_BPS);
    // Allocate all 100 points once. Stable ordering breaks equal remainders.
    final int budget = 10000;
    int[] units = new int[raw.length];
    int sum = Arrays.stream(raw).sum();
    if (sum == 0) throw new IllegalArgumentException("Insufficient historical comparisons");
    for (int i = 0; i < raw.length; i++) units[i] = raw[i] * budget / sum;
    int[] order =
        IntStream.range(0, raw.length)
            .boxed()
            .sorted(Comparator.<Integer>comparingInt(i -> raw[i] * budget % sum).reversed())
            .mapToInt(i -> i)
            .toArray();
    int extra = budget - Arrays.stream(units).sum();
    for (int i = 0; i < extra; i++) units[order[i]]++;
    return units;
  }

  Scale forFight(Fight f) {
    if (!f.day().isBefore(CUTOFF) || !f.labelled()) return baseline;
    int[] w = wins.clone(), n = comparisons.clone();
    update(f, -1, w, n); // Retrospective labels exclude this particular decision.
    return scale(w, n);
  }

  void write(Main.Tsv file, Main.Tsv curves) throws java.io.IOException {
    int[] units = allocations(wins, comparisons);
    for (int i = 0; i < units.length; i++)
      file.row(
          SOURCES[i],
          wins[i],
          comparisons[i],
          basisPoints(wins[i], comparisons[i]) / 100.0,
          units[i] / 100.0,
          category(SOURCES[i]));
    for (Performance.Factor f : Performance.FACTORS) {
      int i = f.ordinal();
      curves.row(f, baseline.cents()[i] / 100.0, references[i], positiveRounds[i]);
    }
  }
}
