import type { AuditEntry } from "@/types/api"
import { Badge } from "@/components/ui/badge"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { AlertTriangle } from "lucide-react"
import { cn } from "@/lib/utils"

interface ReasoningChainProps {
  entries: string[]
  auditEntries?: AuditEntry[]
}

const FRAUD_KEYWORDS = ["signal_fired", "fraud", "SIGNAL_FIRED", "policy clause", "anomaly"]

function isFlagged(text: string): boolean {
  return FRAUD_KEYWORDS.some((kw) => text.includes(kw))
}

export function ReasoningChain({ entries, auditEntries = [] }: ReasoningChainProps) {
  return (
    <ol className="relative space-y-2 border-l-2 border-border pl-4">
      {entries.map((entry, i) => {
        const flagged = isFlagged(entry)
        const matchingAudit = auditEntries.find((a) => a.reasoning_chain.includes(entry))

        return (
          <li key={i} className="relative">
            {/* Timeline dot */}
            <div className={cn(
              "absolute -left-[1.375rem] mt-1 h-2.5 w-2.5 rounded-full border-2 border-background",
              flagged ? "bg-amber-500" : "bg-muted-foreground/40"
            )} />

            {flagged ? (
              <Alert variant="warning" className="py-2">
                <AlertTriangle className="h-3.5 w-3.5" />
                <AlertDescription className="text-xs leading-relaxed">
                  <div className="flex items-center gap-1.5 mb-1">
                    {matchingAudit && (
                      <Badge variant="outline" className="text-[10px] px-1.5 py-0">
                        {matchingAudit.agent_name}
                      </Badge>
                    )}
                    {matchingAudit && (
                      <time className="text-[10px] text-muted-foreground">
                        {new Date(matchingAudit.created_at).toLocaleTimeString("en-IN", {
                          hour: "2-digit", minute: "2-digit", second: "2-digit",
                        })}
                      </time>
                    )}
                  </div>
                  {entry}
                </AlertDescription>
              </Alert>
            ) : (
              <div className="rounded-md border bg-card px-3 py-2">
                <div className="flex items-center gap-1.5 mb-1">
                  {matchingAudit && (
                    <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
                      {matchingAudit.agent_name}
                    </Badge>
                  )}
                  {matchingAudit && (
                    <time className="text-[10px] text-muted-foreground">
                      {new Date(matchingAudit.created_at).toLocaleTimeString("en-IN", {
                        hour: "2-digit", minute: "2-digit", second: "2-digit",
                      })}
                    </time>
                  )}
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">{entry}</p>
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )
}
