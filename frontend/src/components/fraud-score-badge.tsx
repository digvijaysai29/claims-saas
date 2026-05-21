interface FraudScoreBadgeProps {
  score: number;
  /** Renders a smaller pill suitable for list cards */
  compact?: boolean;
}

function getColorClasses(score: number): string {
  if (score < 0.15) return 'bg-green-100 text-green-800 ring-green-600/20';
  if (score <= 0.5) return 'bg-amber-100 text-amber-800 ring-amber-600/20';
  return 'bg-red-100 text-red-800 ring-red-600/20';
}

function getRiskLabel(score: number): string {
  if (score < 0.15) return 'Low Risk';
  if (score <= 0.5) return 'Medium Risk';
  return 'High Risk';
}

/**
 * Color-coded pill displaying the fraud probability score as a percentage.
 * Green < 15 %, amber 15–50 %, red > 50 %.
 */
export function FraudScoreBadge({ score, compact = false }: FraudScoreBadgeProps) {
  const colorClasses = getColorClasses(score);
  const percentage = `${(score * 100).toFixed(1)}%`;
  const label = getRiskLabel(score);

  if (compact) {
    return (
      <span
        className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${colorClasses}`}
        aria-label={`Fraud score: ${percentage} — ${label}`}
      >
        {percentage}
      </span>
    );
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ring-1 ring-inset ${colorClasses}`}
      aria-label={`Fraud score: ${percentage} — ${label}`}
    >
      <span>{label}</span>
      <span className="opacity-70">·</span>
      <span>{percentage}</span>
    </span>
  );
}
