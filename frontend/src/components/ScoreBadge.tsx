export function scoreLevel(score: number | null | undefined): "high" | "mid" | "low" | "none" {
  if (score === null || score === undefined) return "none";
  return score >= 8 ? "high" : score >= 5 ? "mid" : "low";
}

export function ScoreBadge({ score, label }: { score: number | null; label?: string }) {
  if (score === null) return null;
  return (
    <span className={`score s-${scoreLevel(score)}`} aria-label={`Score ${score} out of 10`}>
      {label ?? `${score}/10`}
    </span>
  );
}
