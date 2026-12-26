import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;

/**
 * TSV contract tests. Exercise real parsing and publication in disposable directories. Missing and
 * zero are intentionally distinct. No local fighter data is needed.
 */
public final class ReleaseContracts {
  private static int passed;

  static void check(String label, boolean condition) {
    if (!condition) throw new AssertionError(label);
    passed++;
  }

  static String row(int side) {
    return "id\t2020-01-01\tFlyweight\tDecision - Split\t1\t300\t"
        + side
        + "\t"
        + (side == 1 ? "a\tW" : "b\tL")
        + "\t0".repeat(22);
  }

  static String set(String row, int col, String value) {
    String[] cells = row.split("\t", -1);
    cells[col] = value;
    return String.join("\t", cells);
  }

  static void reject(Path file, String name, String header, String contents) throws IOException {
    Files.writeString(file, header + "\n" + contents + "\n");
    try {
      Fight.read(file);
      throw new AssertionError("Accepted " + name);
    } catch (IOException | IllegalArgumentException expected) {
      passed++;
    }
  }

  static void input(Path file) throws IOException {
    String a = row(1), b = row(2), h = Fight.HEADER;
    reject(file, "wrong header", "old", a + "\n" + b);
    reject(file, "missing corner", h, a);
    reject(file, "wrong width", h, a + "\n" + b + "\tx");
    reject(file, "same fighter", h, a + "\n" + set(b, 7, "a"));
    reject(file, "same corner", h, a + "\n" + set(b, 6, "1"));
    reject(file, "two winners", h, a + "\n" + set(b, 8, "W"));
    reject(file, "missing division", h, set(a, 2, "") + "\n" + set(b, 2, ""));
    reject(file, "mismatched duration", h, a + "\n" + set(b, 5, "200"));
    reject(file, "round gap", h, set(a, 4, "2") + "\n" + set(b, 4, "2"));
    reject(file, "negative count", h, set(a, 9, "-1") + "\n" + b);
    reject(file, "landed above attempts", h, set(a, 17, "1") + "\n" + b);
    reject(file, "inconsistent breakdown", h, set(set(a, 19, "1"), 20, "1") + "\n" + b);
    Files.writeString(file, h + "\n" + set(a, 9, "") + "\n" + b + "\n");
    var parsed = Fight.read(file).get(0);
    check("unknown statistic preserved", Double.isNaN(parsed.total().first()[0]));
    check("known zero preserved", parsed.total().second()[0] == 0);
  }

  static Fight bout(String method, int red, int blue, int seconds) {
    var a = new double[22];
    var b = new double[22];
    a[4] = a[6] = a[10] = a[16] = red;
    b[4] = b[6] = b[10] = b[16] = blue;
    for (int i : new int[] {5, 7, 11, 17}) {
      a[i] = 30;
      b[i] = 30;
    }
    var r = new Fight.Round(seconds, a, b);
    return new Fight(
        "fight", LocalDate.of(2025, 1, 1), "Lightweight", method, "A", "B", "W", List.of(r), r);
  }

  static String verdict(Path dir, Fight f) throws IOException {
    var scale =
        new Calibration.Scale(new int[] {10000, 0, 0, 0, 0, 0}, new double[] {20, 10, 1, 1, 60, 1});
    try (var scores = new Main.Tsv(dir, "scores", "header");
        var results = new Main.Tsv(dir, "results", "header");
        var credits = new Main.Tsv(dir, "credits", "header")) {
      Judging.evaluate(f, scale, scores, results, credits);
    }
    return Files.readString(dir.resolve("results.tsv")).strip();
  }

  static void judging(Path dir) throws IOException {
    String split = "Decision - Split";
    check("no knockout card", verdict(dir, bout("KO/TKO", 3, 1, 120)).equals("header"));
    check("no submission card", verdict(dir, bout("Submission", 1, 1, 30)).equals("header"));
    check("no DQ score", verdict(dir, bout("DQ", 1, 2, 240)).equals("header"));
    check("no finish credits", Files.readAllLines(dir.resolve("credits.tsv")).size() == 1);
    check("no finish round score", Files.readAllLines(dir.resolve("scores.tsv")).size() == 1);
    check("red", verdict(dir, bout(split, 20, 4, 300)).endsWith("fight\t1\t0\t0\t1"));
    check(
        "blue despite official red",
        verdict(dir, bout(split, 1, 4, 300)).endsWith("fight\t0\t1\t0\t2"));
    check("draw", verdict(dir, bout(split, 4, 4, 300)).endsWith("fight\t0\t0\t1\t0"));
    check("unanimous", verdict(dir, bout("Decision - Unanimous", 0, 4, 300)).endsWith("\t2"));
    check("majority", verdict(dir, bout("Decision - Majority", 5, 1, 300)).endsWith("\t1"));
    check(
        "two scores plus private totals",
        Files.readAllLines(dir.resolve("scores.tsv")).size() == 5);
  }

  static void careers(Path dir) throws IOException {
    var c = new Careers();
    c.observe(bout("Decision - Split", 20, 10, 300), new Performance.Pair(60, 30));
    c.observe(bout("KO/TKO", 5, 10, 100), new Performance.Pair(20, 10));
    try (var careers = new Main.Tsv(dir, "career", "header");
        var stats = new Main.Tsv(dir, "stats", "header")) {
      c.write(careers, stats);
    }
    var rows = Files.readAllLines(dir.resolve("career.tsv"));
    String[] red =
        rows.stream().filter(s -> s.startsWith("A\tALL\t")).findFirst().orElseThrow().split("\t");
    check("two fighters two pools", rows.size() == 5);
    check("includes finish", red[2].equals("2"));
    check("duration", red[3].equals("400"));
    check("length weighted", Double.parseDouble(red[4]) == 50);
    check("exposure per minute", Double.parseDouble(red[5]) == 3.75);
    check("pooled accuracy", Math.abs(Double.parseDouble(red[6]) - 25.0 / 60) < 1e-8);
    check(
        "division metrics",
        rows.stream()
            .anyMatch(s -> s.equals(String.join("\t", red).replace("ALL", "Lightweight"))));
    check("opponent isolated", rows.stream().anyMatch(s -> s.startsWith("B\tALL\t2\t400\t25.0")));
    var stats = Files.readAllLines(dir.resolve("stats.tsv"));
    check("metric count", stats.size() == 23);
    check(
        "full rounds only",
        stats.stream().anyMatch(s -> s.startsWith("Lightweight\tsignificant_landed\t2\t15.0")));
  }

  public static void main(String[] args) throws IOException {
    var dir = Path.of(args[0]);
    input(dir.resolve("input.tsv"));
    judging(dir);
    careers(dir);
    System.out.println("Java release contracts passed: " + passed);
  }
}
