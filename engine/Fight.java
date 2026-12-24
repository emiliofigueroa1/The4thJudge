import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** A two-sided bout. A missing measurement is NaN, distinct from an observed zero. */
record Fight(String id, LocalDate day, String division, String method, String a, String b,
             String result, List<Round> rounds, Round total) {
    static final String HEADER = String.join("\t", (
        "fight_id date division method round_no seconds side fighter_id result " +
        "knockdowns submission_attempts reversals control_seconds significant_landed " +
        "significant_attempted total_landed total_attempted takedowns_landed takedowns_attempted " +
        "head_landed head_attempted body_landed body_attempted leg_landed leg_attempted " +
        "distance_landed distance_attempted clinch_landed clinch_attempted ground_landed ground_attempted"
    ).split(" "));

    record Round(int seconds, double[] first, double[] second) {
        double[] forSide(int side) { return side == 1 ? first : second; }
    }

    boolean decision() {
        return switch (method) {
            case "Decision - Unanimous", "Decision - Split", "Decision - Majority" -> true;
            default -> false;
        };
    }

    boolean labelled() {
        return decision() && (result.equals("W") || result.equals("L"));
    }

    private static double[] parseStats(String[] row) {
        double[] x = new double[22];
        for (int i = 0; i < x.length; i++) {
            String cell = row[9+i];
            x[i] = cell.isEmpty() ? Double.NaN : Integer.parseInt(cell);
            if (x[i] < 0) throw new IllegalArgumentException("Negative count in " + row[0]);
        }
        for (int i = 4; i < x.length; i+=2) {
            if (x[i] > x[i+1]) throw new IllegalArgumentException("Landed exceeds attempted in " + row[0]);
        }
        // A target triplet and a position triplet both partition significant strikes.
        if (x[4]>x[6]) throw new IllegalArgumentException("Significant exceeds total in "+row[0]);
        for (int start:new int[]{10,16}) {
            double parts=x[start]+x[start+2]+x[start+4];
            if (Double.isFinite(x[4]) && Double.isFinite(parts) && parts!=x[4])
                throw new IllegalArgumentException("Strike breakdown mismatch in "+row[0]);
        }
        return x;
    }

    private static Fight parse(List<String[]> rows) {
        String[] left = rows.get(0), right = rows.get(1);
        if (left[0].isBlank() || left[2].isBlank() || left[2].equals("ALL") || left[3].isBlank()
            || left[7].isBlank() || right[7].isBlank() || left[7].equals(right[7]))
            throw new IllegalArgumentException("Missing or invalid fight metadata " + left[0]);
        switch (left[8]+"/"+right[8]) {
            case "W/L", "L/W", "D/D", "NC/NC" -> { }
            default -> throw new IllegalArgumentException("Invalid outcome " + left[0]);
        }
        List<Round> rounds = new ArrayList<>();
        double[] sumA = new double[22], sumB = new double[22];
        int time = 0;
        for (int i=0; i<rows.size(); i+=2) {
            String[] x = rows.get(i), y = rows.get(i+1);
            int seconds = Integer.parseInt(x[5]);
            for (int j=0; j<2; j++) {
                String[] row = rows.get(i+j), origin = rows.get(j);
                if (!Arrays.equals(row,0,4,left,0,4) || !row[7].equals(origin[7])
                    || !row[8].equals(origin[8]) || Integer.parseInt(row[4])!=1+i/2
                    || Integer.parseInt(row[6])!=1+j || !row[5].equals(x[5]) || seconds<=0)
                    throw new IllegalArgumentException("Unpaired or inconsistent round " + left[0]);
            }
            double[] first = parseStats(x), second = parseStats(y);
            for (int k=0; k<sumA.length; k++) {
                sumA[k] += first[k];
                sumB[k] += second[k];
            }
            rounds.add(new Round(seconds,first,second));
            time = Math.addExact(time,seconds);
        }
        return new Fight(left[0],LocalDate.parse(left[1]),left[2],left[3],left[7],right[7],left[8],
                         List.copyOf(rounds),new Round(time,sumA,sumB));
    }

    static List<Fight> read(Path input) throws IOException {
        List<Fight> fights = new ArrayList<>();
        var seen = new java.util.HashSet<String>();
        try (BufferedReader in = Files.newBufferedReader(input)) {
            if (!HEADER.equals(in.readLine())) throw new IOException("Expected named TSV input columns");
            String next = in.readLine();
            while (next != null) {
                String id = next.split("\t",2)[0];
                if (!seen.add(id)) throw new IOException("Repeated fight " + id);
                var rows = new ArrayList<String[]>();
                do {
                    String[] row = next.split("\t",-1);
                    if (row.length != 31) throw new IOException("Wrong column count in " + id);
                    rows.add(row);
                    next = in.readLine();
                } while (next != null && next.startsWith(id+"\t"));
                if (rows.size()%2 != 0) throw new IOException("Missing fighter in " + id);
                Fight f = parse(rows);
                if (!fights.isEmpty() && f.day().isBefore(fights.get(fights.size()-1).day()))
                    throw new IOException("Out-of-order event " + id);
                fights.add(f);
            }
        }
        if (fights.isEmpty()) throw new IOException("Empty source");
        return fights;
    }
}
