import java.io.IOException;

/** Exact sensitivity of the published scoring rule. No changes to the archived fight. */
final class Leverage {
  private Leverage() {}

  static int count(Fight.Round r, int side, Performance.Factor factor) {
    return (int) Math.round(factor.observation(r, side) * r.seconds() / 300.0);
  }

  static Performance.Pair remove(
      Fight.Round r, int side, Performance.Factor factor, int units, Calibration.Scale scale) {
    double[] adjusted = r.forSide(side).clone();
    // Work in the six independent channels. Removing a significant strike also
    // reduces total, keeping the number of other strikes constant.
    if (factor == Performance.Factor.significant_landed)
      adjusted[Interactions.column("total_landed")] -= units;
    String key = factor == Performance.Factor.other_landed ? "total_landed" : factor.name();
    adjusted[Interactions.column(key)] -= units;
    return Performance.score(
        new Fight.Round(
            r.seconds(), side == 1 ? adjusted : r.first(), side == 2 ? adjusted : r.second()),
        scale);
  }

  static int threshold(
      Fight.Round r,
      int side,
      Performance.Factor factor,
      Calibration.Scale scale,
      int initial,
      int remaining,
      boolean fight) {
    int low = 1, high = count(r, side, factor) + 1;
    // Only reduce the leading corner (either corner if tied). Its score is monotone.
    while (low < high) {
      int mid = low + (high - low) / 2;
      int vote = remove(r, side, factor, mid, scale).vote();
      boolean changed =
          fight
              ? Integer.signum(remaining + vote) != Integer.signum(remaining + initial)
              : vote != initial;
      if (changed) high = mid;
      else low = mid + 1;
    }
    return low <= count(r, side, factor) ? low : 0;
  }

  static void write(Fight f, Calibration.Scale scale, Main.Tsv output) throws IOException {
    if (!f.decision()) return;
    var rows = f.rounds().stream().map(r -> Performance.breakdown(r, scale)).toList();
    int margin = rows.stream().mapToInt(row -> row.totals().vote()).sum();
    for (int i = 0; i < rows.size(); i++) {
      var row = rows.get(i);
      var r = f.rounds().get(i);
      int vote = row.totals().vote();
      for (int side = 1; side <= 2; side++) {
        for (Performance.Factor factor : Performance.FACTORS) {
          var credit = row.earned()[factor.ordinal()];
          if (credit == null || credit.forSide(side) <= 0) continue;
          double cost =
              row.totals().forSide(side) - remove(r, side, factor, 1, scale).forSide(side);
          int round = 0, fight = 0;
          if (vote == 0 || vote == (side == 1 ? 1 : -1)) {
            round = threshold(r, side, factor, scale, vote, margin - vote, false);
            if (round > 0) fight = threshold(r, side, factor, scale, vote, margin - vote, true);
          }
          output.row(
              f.id(),
              i + 1,
              side,
              factor,
              count(r, side, factor),
              cost,
              round == 0 ? "" : round,
              fight == 0 ? "" : fight);
        }
      }
    }
  }
}
