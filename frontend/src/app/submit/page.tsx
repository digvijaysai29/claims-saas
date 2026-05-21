"use client"

import { useRouter } from "next/navigation"
import { Loader2, Zap } from "lucide-react"
import { useForm, type Resolver } from "react-hook-form"
import { z } from "zod"
import { zodResolver } from "@hookform/resolvers/zod"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import {
  Form, FormControl, FormDescription, FormField, FormItem, FormLabel, FormMessage,
} from "@/components/ui/form"
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select"
import { getToken } from "@/lib/api"
import { useState } from "react"

const submitSchema = z.object({
  source_url: z.string().url("Must be a valid URL (http/https)").or(z.literal("")),
  claimant_name: z.string().min(2, "Name must be at least 2 characters"),
  claimant_phone: z.string().regex(/^\+?[0-9]{10,15}$/, "Enter a valid phone number"),
  claimant_email: z.string().email("Enter a valid email").or(z.literal("")),
  policy_number: z.string().min(1, "Policy number is required"),
  claim_type: z.enum(["HEALTH", "MOTOR", "PROPERTY"]),
  claim_amount: z.coerce.number().positive("Amount must be greater than 0"),
})
type SubmitForm = z.infer<typeof submitSchema>

const SAMPLE_BILLS = [
  { label: "Apollo — ₹2.8L discharge", url: "https://www.w3.org/WAI/WCAG21/Techniques/pdf/img/table-word.jpg", amount: 280000 },
  { label: "Sample PDF bill — ₹1.45L", url: "https://www.africau.edu/images/default/sample.pdf", amount: 145000 },
]

export default function SubmitPage() {
  const router = useRouter()
  const [serverError, setServerError] = useState("")

  const form = useForm<SubmitForm>({
    resolver: zodResolver(submitSchema) as Resolver<SubmitForm>,
    defaultValues: {
      source_url: "",
      claimant_name: "Ravi Kumar",
      claimant_phone: "+919876543210",
      claimant_email: "",
      policy_number: "POL-2024-001",
      claim_type: "HEALTH",
      claim_amount: 180000,
    },
  })

  function loadSample(sample: (typeof SAMPLE_BILLS)[number]) {
    form.setValue("source_url", sample.url)
    form.setValue("claim_amount", sample.amount)
  }

  async function onSubmit(values: SubmitForm) {
    setServerError("")
    const token = getToken()
    if (!token) { router.push("/login"); return }

    try {
      const res = await fetch("/api/v1/claims/", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          policy_number: values.policy_number,
          claimant_name: values.claimant_name,
          claimant_phone: values.claimant_phone,
          claimant_email: values.claimant_email || undefined,
          claim_type: values.claim_type,
          claim_amount: values.claim_amount,
          source_url: values.source_url || null,
        }),
      })
      if (res.status === 401) { router.push("/login"); return }
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error((body as { detail?: string }).detail ?? `HTTP ${res.status}`)
      }
      const claim = (await res.json()) as { id: string }
      router.push(`/claim/${claim.id}`)
    } catch (err) {
      setServerError((err as Error).message)
    }
  }

  const isSubmitting = form.formState.isSubmitting

  return (
    <div className="flex flex-col gap-6 p-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Submit a Claim</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Provide claimant details and a document URL — Sarvam Vision will OCR it and run the full AI pipeline.
        </p>
      </div>

      <Separator />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Main form */}
        <div className="lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Claim Details</CardTitle>
              <CardDescription>All fields marked * are required</CardDescription>
            </CardHeader>
            <CardContent>
              <Form {...form}>
                <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-5">
                  {/* Document URL */}
                  <FormField
                    control={form.control}
                    name="source_url"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Medical Bill URL</FormLabel>
                        <FormControl>
                          <Input placeholder="https://hospital.example.com/bill.pdf" {...field} />
                        </FormControl>
                        <FormDescription>Public-accessible image or PDF of the bill</FormDescription>
                        <FormMessage />
                      </FormItem>
                    )}
                  />

                  {/* Claimant name + phone */}
                  <div className="grid grid-cols-2 gap-4">
                    <FormField
                      control={form.control}
                      name="claimant_name"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Claimant Name *</FormLabel>
                          <FormControl><Input {...field} /></FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                    <FormField
                      control={form.control}
                      name="claimant_phone"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Phone *</FormLabel>
                          <FormControl><Input placeholder="+919876543210" {...field} /></FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  </div>

                  {/* Email */}
                  <FormField
                    control={form.control}
                    name="claimant_email"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Email Address</FormLabel>
                        <FormControl>
                          <Input type="email" placeholder="claimant@example.com" {...field} />
                        </FormControl>
                        <FormDescription>Used for decision notifications (optional)</FormDescription>
                        <FormMessage />
                      </FormItem>
                    )}
                  />

                  {/* Policy + claim type */}
                  <div className="grid grid-cols-2 gap-4">
                    <FormField
                      control={form.control}
                      name="policy_number"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Policy Number *</FormLabel>
                          <FormControl><Input placeholder="POL-2024-001" {...field} /></FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                    <FormField
                      control={form.control}
                      name="claim_type"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Claim Type *</FormLabel>
                          <Select onValueChange={field.onChange} defaultValue={field.value}>
                            <FormControl>
                              <SelectTrigger>
                                <SelectValue placeholder="Select type" />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent>
                              <SelectItem value="HEALTH">Health</SelectItem>
                              <SelectItem value="MOTOR">Motor</SelectItem>
                              <SelectItem value="PROPERTY">Property</SelectItem>
                            </SelectContent>
                          </Select>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  </div>

                  {/* Amount */}
                  <FormField
                    control={form.control}
                    name="claim_amount"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Claim Amount (₹) *</FormLabel>
                        <FormControl>
                          <Input type="number" min={1} step={1} {...field} />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />

                  {serverError && (
                    <Alert variant="destructive">
                      <AlertDescription>{serverError}</AlertDescription>
                    </Alert>
                  )}

                  <Button type="submit" disabled={isSubmitting} className="w-full">
                    {isSubmitting ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Submitting…
                      </>
                    ) : (
                      "Submit Claim & Run Pipeline"
                    )}
                  </Button>
                </form>
              </Form>
            </CardContent>
          </Card>
        </div>

        {/* Sidebar — quick-load + info */}
        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-amber-500" />
                <CardTitle className="text-sm">Quick-load Sample Bills</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              {SAMPLE_BILLS.map((s) => (
                <button
                  key={s.url}
                  type="button"
                  onClick={() => loadSample(s)}
                  className="w-full rounded-md border px-3 py-2 text-left text-xs hover:bg-accent transition-colors"
                >
                  <div className="font-medium">{s.label}</div>
                  <div className="text-muted-foreground">₹{s.amount.toLocaleString("en-IN")}</div>
                </button>
              ))}
            </CardContent>
          </Card>

          <Card className="border-amber-200 bg-amber-50/50">
            <CardContent className="pt-4 space-y-2 text-xs text-amber-900">
              <div className="font-semibold">Pipeline stages after submission</div>
              {["Document OCR (Sarvam Vision)", "Field Extraction (LLM)", "Policy Matching", "Fraud Scoring", "AI Recommendation", "Human Review"].map((s, i) => (
                <div key={s} className="flex items-center gap-2">
                  <Badge variant="outline" className="h-4 w-4 p-0 flex items-center justify-center text-[10px]">{i + 1}</Badge>
                  <span>{s}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
