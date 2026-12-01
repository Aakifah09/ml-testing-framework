public class Marks {
    public static double average(int[] marks) {
        int total = 0;
        for (int m : marks) total += m;
        return total / marks.length;
    }

    public static String grade(int score) {
        if (score > 100 || score < 0) return "invalid";
        if (score >= 90) return "A";
        if (score >= 80) return "B";
        if (score >= 70) return "C";
        return "F";
    }
}
