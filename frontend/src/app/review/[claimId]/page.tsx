import { notFound } from "next/navigation"
import type { Claim, AuditEntry } from "@/types/api"
import { FraudScoreBadge } from "@/components/fraud-score-badge"
import { ReasoningChain } from "@/components/reasoning-chain"
import { DocumentViewer } from "@/components/document-viewer"
import { ApprovalPanel } from "@/components/approval-panel"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Separator } from "@/components/ui/separator"
import Link from "next/link"

interface PageProps {
  params: { claimId: string }
}

async function fetchClaimDetail(claimId: string): Promise<{ claim: Claim; presignedUrl: string | null }> {
  const base = process.env.INTERNAL_API_URL ?? "http://localhost:8000"
  const [claimRes, docsRes] = await Promise.all([
    fetch(`${base}/api/v1/review/${claimId}`, { cache: "no-store" }),
    fetch(`${base}/api/v1/documents/claim/${claimId}/primary-url`, { cache: "no-store" }),
  ])
  if (claimRes.status === 404) notFound()
  if (!claimRes.ok) throw new Error(`Failed to fetch claim: ${claimRes.status}`)
  const claim = (await claimRes.json()) as Claim
  const presignedUrl = docsRes.ok ? ((await docsRes.json()) as { url: string }).url : null
  return { claim, presignedUrl }
}

async function fetchAuditTrail(claimId: string): Promise<AuditEntry[]> {
  const base = process.env.INTERNAL_API_URL ?? "http://localhost:8000"
  const res = await fetch(`${base}/api/v1/audit/${claimId}`, { cache: "no-store" })
  if (!res.ok) return []
  return res.json() as Promise<AuditEntry[]>
}

const STATUS_VARIANT: Record<string, "default" | "secondary" | "destructive" | "success" | "warning" | "info" | "purple"> = {
  SUBMITTED: "secondary", INGESTING: "info", EXTRACTED: "info", SCORED: "info",
  RECOMMENDED: "purple", PENDING_REVIEW: "warning",
  APPROVED: "success", STP_APPROVED: "success", REJECTED: "destructive", ESCALATED: "destructive",
}

export default async function ClaimDetailPage({ params }: PageProps) {
  const [{ claim, presignedUrl }, auditEntries] = await Promise.all([
    fetchClaimDetail(params.claimId),
    fetchAuditTrail(params.claimId),
  ])

  const fmt = (n: number) => `₹${n.toLocaleString("en-IN")}`

  const FIELDS = [
    { label: "Claim ID", value: claim.id, mono: true },
    { label: "Claimant", value: claim.claimant_name },
    { label: "Phone", value: claim.claimant_phone },
    { label: "Email", value: claim.claimant_email ?? "—" },
    { label: "Policy Number", value: claim.policy_number, mono: true },
    { label: "Claim Type", value: claim.claim_type },
    { label: "Claimed Amount", value: fmt(claim.claim_amount) },
    { label: "Approved Amount", value: claim.approved_amount != null ? fmt(claim.approved_amount) : "—" },
  ]

  return (
    <div className="flex flex-col gap-4 p-6">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Link href="/review" className="hover:text-foreground">Review Queue</Link>
        <span>/</span>
        <span className="font-mono text-xs">{claim.id.slice(0, 8)}…</span>
      </div>

      {/* Page title + status */}
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight">
          Adjudicator Workbench
        </h1>
        <Badge variant={STATUS_VARIANT[claim.status] ?? "secondary"} className="text-sm px-3 py-1">
          {claim.status.replace(/_/g, " ")}
        </Badge>
      </div>

      <Separator />

      {/* Two-column layout */}
      <div className="flex gap-6">
        {/* Left 60% */}
        <section className="w-3/5 space-y-4">
          <Tabs defaultValue="details">
            <TabsList>
              <TabsTrigger value="details">Claim Details</TabsTrigger>
              <TabsTrigger value="audit">Audit Trail</TabsTrigger>
            </TabsList>

            <TabsContent value="details" className="space-y-4 mt-3">
              {/* Fields */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm uppercase tracking-wider text-muted-foreground">
                    Claimant & Policy Information
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <table className="w-full text-sm">
                    <tbody className="divide-y divide-border">
                      {FIELDS.map(({ label, value, mono }) => (
                        <tr key={label}>
                          <td className="py-2 pr-4 w-40 font-medium text-muted-foreground">{label}</td>
                          <td className={`py-2 text-foreground ${mono ? "font-mono text-xs" : ""}`}>{value}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>

              {/* Fraud Assessment */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm uppercase tracking-wider text-muted-foreground">
                    Fraud Assessment
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {claim.fraud_score != null ? (
                    <FraudScoreBadge score={claim.fraud_score} />
                  ) : (
                    <p className="text-sm text-muted-foreground">Not yet scored</p>
                  )}
                </CardContent>
              </Card>

              {/* Pipeline reasoning */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm uppercase tracking-wider text-muted-foreground">
                    Pipeline Reasoning
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {claim.reasoning_chain.length > 0 ? (
                    <ReasoningChain entries={claim.reasoning_chain} auditEntries={auditEntries} />
                  ) : (
                    <p className="text-sm text-muted-foreground">No reasoning chain available yet.</p>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="audit" className="mt-3">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm uppercase tracking-wider text-muted-foreground">
                    Full Audit Trail ({auditEntries.length} entries)
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {auditEntries.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No audit entries yet.</p>
                  ) : (
                    <ol className="space-y-3">
                      {auditEntries.map((entry) => (
                        <li key={entry.id} className="rounded-lg border p-3 text-xs space-y-1">
                          <div className="flex items-center justify-between">
                            <Badge variant="secondary" className="text-[10px]">{entry.agent_name}</Badge>
                            <time className="text-muted-foreground">
                              {new Date(entry.created_at).toLocaleString("en-IN")}
                            </time>
                          </div>
                          <p className="font-medium">{entry.action}</p>
                          <p className="text-muted-foreground font-mono">{entry.actor_type} · {entry.actor_id || "system"}</p>
                        </li>
                      ))}
                    </ol>
                  )}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </section>

        {/* Right 40% */}
        <section className="w-2/5 space-y-4">
          <Card className="overflow-hidden">
            <CardHeader className="py-3 border-b">
              <CardTitle className="text-sm uppercase tracking-wider text-muted-foreground">
                Supporting Document
              </CardTitle>
            </CardHeader>
            <DocumentViewer presignedUrl={presignedUrl} />
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm uppercase tracking-wider text-muted-foreground">
                Adjudicator Decision
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ApprovalPanel claimId={claim.id} claimAmount={claim.claim_amount} />
            </CardContent>
          </Card>
        </section>
      </div>
    </div>
  )
}
