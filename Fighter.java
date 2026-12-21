import java.util.Collections;
import java.util.Map;
import java.util.Objects;

/** One fighter's pre-fight profile and optional performance in a single fight. */
public final class Fighter {
    public enum Corner { RED, BLUE }

    public final String name;
    public final Corner corner;
    public final int ageAtFightYears;
    public final double heightCm;
    public final double reachCm;
    // Earlier decisions only. Draws break a streak and do not count as wins or losses.
    public final int priorDecisionWins;
    public final int priorDecisionLosses;
    public final int priorDecisionWinStreak;

    // Counts for this fight only.
    // Null means unrecorded. Zero means recorded with no occurrences.
    // Target and position counts refer to significant strikes.
    public final Integer significantStrikesLanded;
    public final Integer significantStrikesAttempted;
    public final Integer totalStrikesLanded;
    public final Integer totalStrikesAttempted;
    public final Integer significantStrikesLandedToHead;
    public final Integer significantStrikesAttemptedToHead;
    public final Integer significantStrikesLandedToBody;
    public final Integer significantStrikesAttemptedToBody;
    public final Integer significantStrikesLandedToLegs;
    public final Integer significantStrikesAttemptedToLegs;
    public final Integer significantStrikesLandedAtDistance;
    public final Integer significantStrikesAttemptedAtDistance;
    public final Integer significantStrikesLandedOnGround;
    public final Integer significantStrikesAttemptedOnGround;
    public final Integer significantStrikesAttemptedInClinch;
    public final Integer takedownsAttempted;
    public final Integer controlTimeSeconds;
    public final Integer knockdowns, takedownsLanded, submissionAttempts, reversals;
    public final Double takedownAccuracy, opponentAttackFailureRate;

    // Fractions from 0 to 1. No attempts means accuracy is undefined.
    public final Double significantStrikeAccuracy;
    public final Double totalStrikeAccuracy;
    public final Double significantStrikeAccuracyToHead;
    public final Double significantStrikeAccuracyAtDistance;

    public Fighter(String name, Corner corner, int ageAtFightYears, double heightCm,
                   double reachCm, int priorDecisionWins, int priorDecisionLosses,
                   int priorDecisionWinStreak) {
        this(name, corner, ageAtFightYears, heightCm, reachCm,
                priorDecisionWins, priorDecisionLosses, priorDecisionWinStreak,
                Collections.emptyMap());
    }

    /**
     * Supply one fighter's counts keyed by the SQLite fighter_totals column names.
     * Missing keys or SQL NULL values are allowed. Extra columns are ignored.
     * Accuracy is computed from counts so the two cannot disagree.
     */
    public Fighter(String name, Corner corner, int ageAtFightYears, double heightCm,
                   double reachCm, int priorDecisionWins, int priorDecisionLosses,
                   int priorDecisionWinStreak,
                   Map<String, Integer> stats) {
        Objects.requireNonNull(stats, "Stats map is required.");
        if (name == null || name.trim().isEmpty()) {
            throw new IllegalArgumentException("A fighter needs a name.");
        }
        if (ageAtFightYears <= 0 || !Double.isFinite(heightCm) || heightCm <= 0
                || !Double.isFinite(reachCm) || reachCm <= 0) {
            throw new IllegalArgumentException("Age, height and reach must be positive and finite.");
        }
        if (priorDecisionWins < 0 || priorDecisionLosses < 0
                || priorDecisionWinStreak < 0 || priorDecisionWinStreak > priorDecisionWins) {
            throw new IllegalArgumentException("Invalid decision record or decision win streak.");
        }
        this.name = name.trim();
        this.corner = Objects.requireNonNull(corner, "Corner is required.");
        this.ageAtFightYears = ageAtFightYears;
        this.heightCm = heightCm;
        this.reachCm = reachCm;
        this.priorDecisionWins = priorDecisionWins;
        this.priorDecisionLosses = priorDecisionLosses;
        this.priorDecisionWinStreak = priorDecisionWinStreak;

        significantStrikesLanded = count(stats, "significant_landed");
        significantStrikesAttempted = count(stats, "significant_attempted");
        validatePair("significant", significantStrikesLanded, significantStrikesAttempted);
        totalStrikesLanded = count(stats, "total_landed");
        totalStrikesAttempted = count(stats, "total_attempted");
        validatePair("total", totalStrikesLanded, totalStrikesAttempted);
        significantStrikesLandedToHead = count(stats, "head_landed");
        significantStrikesAttemptedToHead = count(stats, "head_attempted");
        validatePair("head", significantStrikesLandedToHead, significantStrikesAttemptedToHead);
        significantStrikesLandedToBody = count(stats, "body_landed");
        significantStrikesAttemptedToBody = count(stats, "body_attempted");
        validatePair("body", significantStrikesLandedToBody, significantStrikesAttemptedToBody);
        significantStrikesLandedToLegs = count(stats, "leg_landed");
        significantStrikesAttemptedToLegs = count(stats, "leg_attempted");
        validatePair("leg", significantStrikesLandedToLegs, significantStrikesAttemptedToLegs);
        significantStrikesLandedAtDistance = count(stats, "distance_landed");
        significantStrikesAttemptedAtDistance = count(stats, "distance_attempted");
        validatePair("distance", significantStrikesLandedAtDistance, significantStrikesAttemptedAtDistance);
        significantStrikesLandedOnGround = count(stats, "ground_landed");
        significantStrikesAttemptedOnGround = count(stats, "ground_attempted");
        validatePair("ground", significantStrikesLandedOnGround, significantStrikesAttemptedOnGround);
        significantStrikesAttemptedInClinch = count(stats, "clinch_attempted");
        takedownsAttempted = count(stats, "takedowns_attempted");
        knockdowns = count(stats, "knockdowns");
        takedownsLanded = count(stats, "takedowns_landed");
        validatePair("takedowns", takedownsLanded, takedownsAttempted);
        submissionAttempts = count(stats, "submission_attempts");
        reversals = count(stats, "reversals");
        takedownAccuracy = accuracy(takedownsLanded, takedownsAttempted);
        // The defense proxy pools opponent significant strikes and takedowns.
        Integer sl = count(stats, "opponent_significant_landed");
        Integer sa = count(stats, "opponent_significant_attempted");
        Integer tl = count(stats, "opponent_takedowns_landed");
        Integer ta = count(stats, "opponent_takedowns_attempted");
        validatePair("opponent significant", sl, sa);
        validatePair("opponent takedowns", tl, ta);
        opponentAttackFailureRate = sl == null || sa == null || tl == null || ta == null || sa+ta == 0
                ? null : (double)(sa+ta-sl-tl)/(sa+ta);
        controlTimeSeconds = count(stats, "control_seconds");

        significantStrikeAccuracy = accuracy(significantStrikesLanded, significantStrikesAttempted);
        totalStrikeAccuracy = accuracy(totalStrikesLanded, totalStrikesAttempted);
        significantStrikeAccuracyToHead = accuracy(
                significantStrikesLandedToHead, significantStrikesAttemptedToHead);
        significantStrikeAccuracyAtDistance = accuracy(
                significantStrikesLandedAtDistance, significantStrikesAttemptedAtDistance);
    }

    private static Integer count(Map<String, Integer> stats, String key) {
        Integer value = stats.get(key);
        if (value != null && value < 0) {
            throw new IllegalArgumentException(key + " cannot be negative.");
        }
        return value;
    }

    private static void validatePair(String type, Integer landed, Integer attempted) {
        if (landed != null && attempted != null && landed > attempted) {
            throw new IllegalArgumentException(type + " landed exceeds attempted.");
        }
    }

    private static Double accuracy(Integer landed, Integer attempted) {
        if (landed == null || attempted == null || attempted == 0) {
            return null;
        }
        return (double) landed / attempted;
    }

    /** Win fraction among earlier decisions with a winner. Defaults to 0.5 with no record. */
    public double priorDecisionWinRate() {
        double fights = (double) priorDecisionWins + priorDecisionLosses;
        return fights == 0 ? 0.5 : priorDecisionWins / fights;
    }

    /**
     * Experimental pre-fight comparison from 0 to 100, with 50 even.
     * These hand-picked weights do not estimate probabilities or score rounds.
     * Corner is recorded for later analysis and carries no points.
     */
    public double preFightScoreAgainst(Fighter opponent) {
        Objects.requireNonNull(opponent, "An opponent is required.");

        // Each weight is the most points that factor can add or subtract.
        double recordPoints = 30 * (priorDecisionWinRate() - opponent.priorDecisionWinRate());
        double streakPoints = 10 * capped((priorDecisionWinStreak - opponent.priorDecisionWinStreak) / 5.0);
        double reachPoints = 5 * capped((reachCm - opponent.reachCm) / 15.0);
        double heightPoints = 3 * capped((heightCm - opponent.heightCm) / 15.0);

        // Provisional assumption: favor proximity to age 30, up to a 10-year gap.
        double ageDifference = Math.abs(opponent.ageAtFightYears - 30)
                - Math.abs(ageAtFightYears - 30);
        double agePoints = 2 * capped(ageDifference / 10.0);

        return 50 + recordPoints + streakPoints + reachPoints + heightPoints + agePoints;
    }

    private static double capped(double value) {
        return Math.max(-1, Math.min(1, value));
    }
}
