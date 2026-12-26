import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** File-based batch entrypoint. Run in a fresh staging directory before publication. */
public final class Main {
  private Main() {}

  static final class Tsv implements AutoCloseable {
    private final BufferedWriter out;

    Tsv(Path dir, String name, String header) throws IOException {
      out = Files.newBufferedWriter(dir.resolve(name + ".tsv"));
      out.write(header.replace(' ', '\t'));
      out.newLine();
    }

    void row(Object... columns) throws IOException {
      for (int i = 0; i < columns.length; i++) {
        String value = columns[i].toString();
        if (value.indexOf('\t') >= 0 || value.indexOf('\n') >= 0 || value.indexOf('\r') >= 0)
          throw new IOException("Invalid tabular field");
        if (i != 0) out.write('\t');
        out.write(value);
      }
      out.newLine();
    }

    @Override
    public void close() throws IOException {
      out.close();
    }
  }

  public static void main(String[] args) throws IOException {
    if (args.length != 2) throw new IllegalArgumentException("Usage: Main INPUT.tsv OUTPUTDIR");
    var fights = Fight.read(Path.of(args[0]));
    var calibration = new Calibration(fights);
    var ratings = new Ratings();
    var careers = new Careers();
    var interactions = new Interactions();
    Path dir = Files.createDirectories(Path.of(args[1]));
    try (var factors = new Tsv(dir, "weights", "factor wins comparisons percent points category");
        var curves = new Tsv(dir, "curves", "factor points reference_90_per_5min positive_rounds");
        var credits = new Tsv(dir, "round_credits", "fight_id round_no side factor points");
        var scores = new Tsv(dir, "scores", "fight_id round_no side fighter_id score");
        var verdicts = new Tsv(dir, "verdicts", "fight_id rounds_a rounds_b ties winner_side");
        var contexts =
            new Tsv(
                dir, "round_context", "fight_id round_no side n produced faced volume conversion");
        var responses =
            new Tsv(
                dir,
                "round_response",
                "fight_id round_no side exposure threshold observed starting following n"
                    + " mean_change min_change max_change");
        var leverage =
            new Tsv(
                dir,
                "round_leverage",
                "fight_id round_no side factor units last_point round_change fight_change");
        var board = new Tsv(dir, "ratings", "fighter_id division rating bouts provisional rank");
        var history = new Tsv(dir, "history", "fight_id fighter_id division before after");
        var distribution = new Tsv(dir, "division_stats", "division metric n mean p25 median p75");
        var career =
            new Tsv(
                dir,
                "careers",
                "fighter_id division bouts seconds performance "
                    + "significant_landed_per_minute significant_accuracy takedowns_per_15 "
                    + "knockdowns_per_15 control_per_15")) {
      calibration.write(factors, curves);
      int start = 0;
      while (start < fights.size()) {
        int end = start + 1;
        while (end < fights.size() && fights.get(end).day().equals(fights.get(start).day())) end++;
        var day = fights.subList(start, end);
        interactions.day(day, contexts, responses);
        for (Fight f : day) {
          var scale = calibration.forFight(f);
          var performance = Judging.evaluate(f, scale, scores, verdicts, credits);
          Leverage.write(f, scale, leverage);
          careers.observe(f, performance);
        }
        ratings.replayDay(day, history);
        start = end;
      }
      ratings.write(board);
      careers.write(career, distribution);
    }
    System.out.println("Processed " + fights.size() + " fights");
  }
}
