import { ShieldAlert, ShieldCheck, ShieldX } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

interface FraudScoreBadgeProps {
  score: number
  compact?: boolean
}

function getVariant(score: number) {
  if (score < 0.15) return { variant: "success" as const, label: "Low Risk", Icon: ShieldCheck }
  if (score <= 0.5) return { variant: "warning" as const, label: "Medium Risk", Icon: ShieldAlert }
  return { variant: "destructive" as const, label: "High Risk", Icon: ShieldX }
}

export function FraudScoreBadge({ score, compact = false }: FraudScoreBadgeProps) {
  const { variant, label, Icon } = getVariant(score)
  const pct = `${(score * 100).toFixed(1)}%`

  if (compact) {
    return (
      <Badge variant={variant} aria-label={`Fraud score: ${pct} — ${label}`}>
        {pct}
      </Badge>
    )
  }

  return (
    <div className="flex items-center gap-3">
      <Badge
        variant={variant}
        className={cn("text-sm px-3 py-1 gap-1.5")}
        aria-label={`Fraud score: ${pct} — ${label}`}
      >
        <Icon className="h-3.5 w-3.5" />
        {label}
        <span className="opacity-70">·</span>
        {pct}
      </Badge>
      {/* Visual bar */}
      <div className="flex-1 max-w-[120px]">
        <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
          <div
            className={cn(
              "h-full rounded-full transition-all",
              score < 0.15 ? "bg-green-500" : score <= 0.5 ? "bg-amber-500" : "bg-red-500"
            )}
            style={{ width: `${Math.min(score * 100, 100)}%` }}
          />
        </div>
      </div>
    </div>
  )
}
