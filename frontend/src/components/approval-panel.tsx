"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { CheckCircle2, XCircle, AlertTriangle, Loader2 } from "lucide-react"
import { useForm, type Resolver } from "react-hook-form"
import { z } from "zod"
import { zodResolver } from "@hookform/resolvers/zod"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { Input } from "@/components/ui/input"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Separator } from "@/components/ui/separator"
import {
  Dialog, DialogContent, DialogDescription, DialogFooter,
  DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import {
  Form, FormControl, FormField, FormItem, FormLabel, FormMessage,
} from "@/components/ui/form"
import { getToken } from "@/lib/api"

const approveSchema = z.object({
  approved_amount: z.coerce.number().positive("Amount must be greater than 0"),
  notes: z.string().optional(),
})
type ApproveForm = z.infer<typeof approveSchema>

const rejectSchema = z.object({
  notes: z.string().min(10, "Please provide a reason (min 10 characters)"),
})
type RejectForm = z.infer<typeof rejectSchema>

type Decision = "APPROVED" | "REJECTED" | "ESCALATED"

interface ApprovalPanelProps {
  claimId: string
  claimAmount?: number
}

async function submitDecision(
  claimId: string,
  decision: Decision,
  payload: Record<string, unknown>
): Promise<void> {
  const token = getToken()
  if (!token) throw new Error("Not authenticated")
  const res = await fetch(`/api/v1/review/queue/${claimId}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ decision, ...payload }),
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error((body as { detail?: string }).detail ?? `HTTP ${res.status}`)
  }
}

export function ApprovalPanel({ claimId, claimAmount }: ApprovalPanelProps) {
  const router = useRouter()
  const [result, setResult] = useState<{ success: boolean; decision?: Decision; message?: string } | null>(null)
  const [approveOpen, setApproveOpen] = useState(false)
  const [rejectOpen, setRejectOpen] = useState(false)
  const [escalating, setEscalating] = useState(false)
  const [escalateNotes, setEscalateNotes] = useState("")

  const approveForm = useForm<ApproveForm>({
    resolver: zodResolver(approveSchema) as Resolver<ApproveForm>,
    defaultValues: { approved_amount: claimAmount ?? 0, notes: "" },
  })

  const rejectForm = useForm<RejectForm>({
    resolver: zodResolver(rejectSchema),
    defaultValues: { notes: "" },
  })

  async function onApprove(values: ApproveForm) {
    try {
      await submitDecision(claimId, "APPROVED", {
        approved_amount: values.approved_amount,
        notes: values.notes,
      })
      setApproveOpen(false)
      setResult({ success: true, decision: "APPROVED" })
      setTimeout(() => router.push("/review"), 2000)
    } catch (err) {
      setResult({ success: false, message: (err as Error).message })
    }
  }

  async function onReject(values: RejectForm) {
    try {
      await submitDecision(claimId, "REJECTED", { notes: values.notes })
      setRejectOpen(false)
      setResult({ success: true, decision: "REJECTED" })
      setTimeout(() => router.push("/review"), 2000)
    } catch (err) {
      setResult({ success: false, message: (err as Error).message })
    }
  }

  async function onEscalate() {
    setEscalating(true)
    try {
      await submitDecision(claimId, "ESCALATED", { notes: escalateNotes })
      setResult({ success: true, decision: "ESCALATED" })
      setTimeout(() => router.push("/review"), 2000)
    } catch (err) {
      setResult({ success: false, message: (err as Error).message })
    } finally {
      setEscalating(false)
    }
  }

  if (result?.success) {
    return (
      <Alert variant={result.decision === "APPROVED" ? "success" : result.decision === "REJECTED" ? "destructive" : "warning"}>
        <CheckCircle2 className="h-4 w-4" />
        <AlertTitle>Decision Recorded</AlertTitle>
        <AlertDescription>
          Claim marked as <strong>{result.decision}</strong>. Returning to queue…
        </AlertDescription>
      </Alert>
    )
  }

  return (
    <div className="space-y-3">
      {result && !result.success && (
        <Alert variant="destructive">
          <AlertDescription>{result.message}</AlertDescription>
        </Alert>
      )}

      <Button variant="success" className="w-full" onClick={() => setApproveOpen(true)}>
        <CheckCircle2 className="mr-2 h-4 w-4" /> Approve Claim
      </Button>

      <Button variant="destructive" className="w-full" onClick={() => setRejectOpen(true)}>
        <XCircle className="mr-2 h-4 w-4" /> Reject Claim
      </Button>

      <Separator />

      <div className="space-y-2">
        <Textarea
          placeholder="Escalation reason (optional)…"
          value={escalateNotes}
          onChange={(e) => setEscalateNotes(e.target.value)}
          rows={2}
          className="text-sm"
        />
        <Button variant="warning" className="w-full" onClick={onEscalate} disabled={escalating}>
          {escalating ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Escalating…</> : <><AlertTriangle className="mr-2 h-4 w-4" /> Escalate to Senior</>}
        </Button>
      </div>

      {/* Approve Dialog */}
      <Dialog open={approveOpen} onOpenChange={setApproveOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Confirm Approval</DialogTitle>
            <DialogDescription>
              Enter the approved payout amount. Recorded in the IRDAI audit log.
            </DialogDescription>
          </DialogHeader>
          <Form {...approveForm}>
            <form onSubmit={approveForm.handleSubmit(onApprove)} className="space-y-4">
              <FormField control={approveForm.control} name="approved_amount" render={({ field }) => (
                <FormItem>
                  <FormLabel>Approved Amount (₹)</FormLabel>
                  <FormControl><Input type="number" min={1} {...field} /></FormControl>
                  <FormMessage />
                </FormItem>
              )} />
              <FormField control={approveForm.control} name="notes" render={({ field }) => (
                <FormItem>
                  <FormLabel>Notes (optional)</FormLabel>
                  <FormControl><Textarea placeholder="Adjudicator notes…" rows={2} {...field} /></FormControl>
                  <FormMessage />
                </FormItem>
              )} />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setApproveOpen(false)}>Cancel</Button>
                <Button type="submit" variant="success" disabled={approveForm.formState.isSubmitting}>
                  {approveForm.formState.isSubmitting ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Approving…</> : "Confirm Approval"}
                </Button>
              </DialogFooter>
            </form>
          </Form>
        </DialogContent>
      </Dialog>

      {/* Reject Dialog */}
      <Dialog open={rejectOpen} onOpenChange={setRejectOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Confirm Rejection</DialogTitle>
            <DialogDescription>
              The claimant will be notified and may appeal within 30 days per IRDAI guidelines.
            </DialogDescription>
          </DialogHeader>
          <Form {...rejectForm}>
            <form onSubmit={rejectForm.handleSubmit(onReject)} className="space-y-4">
              <FormField control={rejectForm.control} name="notes" render={({ field }) => (
                <FormItem>
                  <FormLabel>Rejection Reason *</FormLabel>
                  <FormControl>
                    <Textarea placeholder="e.g. Diagnosis not covered under policy exclusion clause 4.3…" rows={4} {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )} />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setRejectOpen(false)}>Cancel</Button>
                <Button type="submit" variant="destructive" disabled={rejectForm.formState.isSubmitting}>
                  {rejectForm.formState.isSubmitting ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Rejecting…</> : "Confirm Rejection"}
                </Button>
              </DialogFooter>
            </form>
          </Form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
