"use client"

import { useCallback, useEffect } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import useSWR from "swr"
import {
  FileText, Search, ClipboardCheck, ShieldAlert, Lightbulb, User,
  CheckCircle2, Loader2, Clock,
} from "lucide-react"
import { authFetcher } from "@/lib/api"
import type { Claim, AuditEntry } from "@/types/api"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Separator } from "@/components/ui/separator"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { Progress } from "@/components/ui/progress"
import { cn } from "@/lib/utils"

const PIPELINE_STAGES = [
  { agent: "DocumentIngestionAgent", label: "OCR & Ingestion", Icon: FileText },
  { agent: "ExtractionAgent", label: "Field Extraction", Icon: Search },
  { agent: "PolicyMatchAgent", label: "Policy Validation", Icon: ClipboardCheck },
  { agent: "FraudScoringAgent", label: "Fraud Scoring", Icon: ShieldAlert },
  { agent: "RecommendationAgent", label: "AI Recommendation", Icon: Lightbulb },
  { agent: "HumanReviewAgent", label: "Review Queue", Icon: User },
]

const TERMINAL = new Set(["PENDING_REVIEW", "APPROVED", "STP_APPROVED", "REJECTED", "ESCALATED"])

const STATUS_VARIANT: Record<string, "default" | "secondary" | "destructive" | "success" | "warning" | "info" | "purple"> = {
  SUBMITTED: "secondary",
  INGESTING: "info",
  EXTRACTED: "info",
  SCORED: "info",
  RECOMMENDED: "purple",
  PENDING_REVIEW: "warning",
  APPROVED: "success",
  STP_APPROVED: "success",
  REJECTED: "destructive",
  ESCALATED: "destructive",
}

export default function ClaimTrackerPage({ params }: { params: { claimId: string } }) {
  const router = useRouter()
  const { claimId } = params

  const { data: claim, error: claimErr } = useSWR<Claim>(
    `/api/v1/claims/${claimId}`,
    authFetcher<Claim>,
    { refreshInterval: 3000 }
  )

  const { data: audit } = useSWR<AuditEntry[]>(
    `/api/v1/audit/?claim_id=${claimId}&limit=50`,
    authFetcher<AuditEntry[]>,
    { refreshInterval: 3000 }
  )

  const handleUnauth = useCallback(() => {
    if (claimErr?.message === "UNAUTHENTICATED") router.push("/login")
  }, [claimErr, router])
  useEffect(() => { handleUnauth() }, [handleUnauth])

  const byAgent = Object.fromEntries((audit ?? []).map((e) => [e.agent_name, e]))
  const doneCount = PIPELINE_STAGES.filter((s) => byAgent[s.agent]).length
  const progressPct = Math.round((doneCount / PIPELINE_STAGES.length) * 100)
  const isDone = claim && TERMINAL.has(claim.status)

  const fraudScore = claim?.fraud_score ?? null
  const fraudPct = fraudScore !== null ? Math.round(fraudScore * 100) : null

  return (
    <div className="flex flex-col gap-6 p-6">
      {/* Breadcrumb + actions */}
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 text-sm text-muted-foreground mb-1">
            <Link href="/" className="hover:text-foreground">Dashboard</Link>
            <span>/</span>
            <span>Claim Tracker</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Pipeline Tracker</h1>
          <p className="font-mono text-xs text-muted-foreground mt-0.5">{claimId}</p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href="/submit">← New Claim</Link>
          </Button>
          {isDone && (
            <Button asChild size="sm">
              <Link href="/review">Review Queue →</Link>
            </Button>
          )}
        </div>
      </div>

      <Separator />

      {/* Claim summary */}
      {claim ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {[
            { label: "Claimant", value: claim.claimant_name },
            { label: "Amount", value: `₹${Number(claim.claim_amount).toLocaleString("en-IN")}` },
            { label: "Claim Type", value: claim.claim_type },
            {
              label: "Fraud Risk",
              value: fraudPct !== null ? `${fraudPct}%` : "—",
              highlight: fraudPct !== null
                ? fraudPct >= 75 ? "text-red-600 font-bold"
                : fraudPct >= 40 ? "text-amber-600 font-semibold"
                : "text-green-600 font-semibold"
                : undefined,
            },
          ].map(({ label, value, highlight }) => (
            <Card key={label}>
              <CardContent className="pt-4">
                <p className="text-xs text-muted-foreground">{label}</p>
                <p className={cn("mt-1 text-sm font-semibold", highlight)}>{value}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <Card key={i}><CardContent className="pt-4 h-16 animate-pulse bg-muted rounded" /></Card>
          ))}
        </div>
      )}

      {/* Status + progress */}
      {claim && (
        <Card>
          <CardContent className="pt-5 space-y-3">
            <div className="flex items-center justify-between text-sm">
              <div className="flex items-center gap-2">
                <span className="text-muted-foreground">Status:</span>
                <Badge variant={STATUS_VARIANT[claim.status] ?? "secondary"}>
                  {claim.status.replace(/_/g, " ")}
                </Badge>
              </div>
              {!isDone && (
                <span className="flex items-center gap-1.5 text-xs text-blue-600">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  Pipeline running…
                </span>
              )}
              {isDone && (
                <span className="flex items-center gap-1.5 text-xs text-green-600">
                  <CheckCircle2 className="h-3 w-3" />
                  Complete
                </span>
              )}
            </div>
            <Progress value={progressPct} className="h-1.5" />
            <p className="text-xs text-muted-foreground">
              {doneCount} of {PIPELINE_STAGES.length} stages complete
            </p>
          </CardContent>
        </Card>
      )}

      {/* Stage cards */}
      <div className="space-y-2">
        {PIPELINE_STAGES.map((stage, idx) => {
          const entry = byAgent[stage.agent]
          const done = Boolean(entry)
          const running = !done && !isDone && idx === doneCount
          const pending = !done && !running
          const { Icon } = stage

          return (
            <Collapsible key={stage.agent} defaultOpen={done}>
              <Card className={cn(
                "transition-colors",
                done && "border-green-200 bg-green-50/50",
                running && "border-blue-200 bg-blue-50/50",
              )}>
                <CollapsibleTrigger className="w-full">
                  <CardHeader className="py-3">
                    <div className="flex items-center gap-3">
                      <div className={cn(
                        "flex h-8 w-8 items-center justify-center rounded-lg",
                        done ? "bg-green-100 text-green-700" : running ? "bg-blue-100 text-blue-700" : "bg-muted text-muted-foreground"
                      )}>
                        <Icon className="h-4 w-4" />
                      </div>
                      <CardTitle className="flex-1 text-left text-sm font-medium">{stage.label}</CardTitle>
                      {done && <span className="flex items-center gap-1 text-xs text-green-600"><CheckCircle2 className="h-3.5 w-3.5" /> Done</span>}
                      {running && <span className="flex items-center gap-1 text-xs text-blue-600"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Running</span>}
                      {pending && <span className="flex items-center gap-1 text-xs text-muted-foreground"><Clock className="h-3.5 w-3.5" /> Pending</span>}
                    </div>
                  </CardHeader>
                </CollapsibleTrigger>

                {entry && (
                  <CollapsibleContent>
                    <CardContent className="pt-0 space-y-3">
                      <Separator />
                      {Object.keys(entry.output_snapshot).length > 0 && (
                        <div className="flex flex-wrap gap-2">
                          {Object.entries(entry.output_snapshot).map(([k, v]) => (
                            <span key={k} className="rounded-md border bg-background px-2 py-0.5 text-xs">
                              <span className="text-muted-foreground">{k}: </span>
                              <span className="font-medium">
                                {typeof v === "number" ? v.toFixed(2) : String(v).slice(0, 80)}
                              </span>
                            </span>
                          ))}
                        </div>
                      )}
                      <ol className="space-y-0.5">
                        {entry.reasoning_chain.map((step, i) => (
                          <li key={i} className="font-mono text-xs leading-relaxed text-muted-foreground">{step}</li>
                        ))}
                      </ol>
                    </CardContent>
                  </CollapsibleContent>
                )}
              </Card>
            </Collapsible>
          )
        })}
      </div>

      {/* Full reasoning chain */}
      {claim?.reasoning_chain && claim.reasoning_chain.length > 0 && (
        <Collapsible>
          <Card>
            <CollapsibleTrigger className="w-full">
              <CardHeader className="py-3">
                <CardTitle className="text-sm font-medium text-left">
                  Full Reasoning Chain ({claim.reasoning_chain.length} steps)
                </CardTitle>
              </CardHeader>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <CardContent className="pt-0">
                <Separator className="mb-3" />
                <ol className="space-y-0.5">
                  {claim.reasoning_chain.map((step, i) => (
                    <li key={i} className="font-mono text-xs leading-relaxed text-muted-foreground">{step}</li>
                  ))}
                </ol>
              </CardContent>
            </CollapsibleContent>
          </Card>
        </Collapsible>
      )}
    </div>
  )
}
