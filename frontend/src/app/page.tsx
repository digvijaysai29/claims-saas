"use client"

import Link from "next/link"
import { FileText, ClipboardCheck, Clock, TrendingUp, FilePlus, ClipboardList } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"

const STATS = [
  { label: "Claims Today", value: "—", icon: FileText, description: "Submitted in last 24h", variant: "info" as const },
  { label: "Pending Review", value: "—", icon: ClipboardCheck, description: "Awaiting adjudicator", variant: "warning" as const },
  { label: "Avg. Pipeline Time", value: "—", icon: Clock, description: "OCR → recommendation", variant: "default" as const },
  { label: "Auto-Processed (STP)", value: "—", icon: TrendingUp, description: "Straight-through today", variant: "success" as const },
]

export default function DashboardPage() {
  return (
    <div className="flex flex-col gap-6 p-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Overview of claims activity — IRDAI-compliant adjudication platform
        </p>
      </div>

      <Separator />

      {/* KPI grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {STATS.map(({ label, value, icon: Icon, description }) => (
          <Card key={label}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
              <Icon className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{value}</div>
              <p className="text-xs text-muted-foreground mt-1">{description}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Quick actions */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-muted-foreground">
          Quick Actions
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Card className="hover:shadow-md transition-shadow">
            <CardHeader>
              <div className="flex items-start justify-between">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                  <FilePlus className="h-5 w-5 text-primary" />
                </div>
                <Badge variant="info">Insurer</Badge>
              </div>
              <CardTitle className="text-base">Submit New Claim</CardTitle>
              <CardDescription>
                Upload documents and start the AI-powered extraction pipeline.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button asChild className="w-full">
                <Link href="/submit">Submit a Claim</Link>
              </Button>
            </CardContent>
          </Card>

          <Card className="hover:shadow-md transition-shadow">
            <CardHeader>
              <div className="flex items-start justify-between">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-100">
                  <ClipboardList className="h-5 w-5 text-amber-700" />
                </div>
                <Badge variant="warning">Adjudicator</Badge>
              </div>
              <CardTitle className="text-base">Review Queue</CardTitle>
              <CardDescription>
                Claims awaiting human adjudication, sorted by priority and fraud score.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button asChild variant="outline" className="w-full">
                <Link href="/review">Open Review Queue</Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Compliance note */}
      <Card className="border-blue-200 bg-blue-50/50">
        <CardContent className="flex items-start gap-3 pt-4">
          <div className="mt-0.5 h-2 w-2 shrink-0 rounded-full bg-blue-500" />
          <p className="text-xs text-blue-800">
            <span className="font-semibold">IRDAI Compliance Active</span> — All claims are processed with
            mandatory human review. Data is stored exclusively in ap-south-1 (Mumbai). Audit logs are
            INSERT-only and retained for 7 years per regulatory requirement.
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
