"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import useSWR from "swr"
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  flexRender,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table"
import { formatDistanceToNow, differenceInHours } from "date-fns"
import { ArrowUpDown, Search, AlertTriangle } from "lucide-react"
import { authFetcher } from "@/lib/api"
import type { Claim } from "@/types/api"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Separator } from "@/components/ui/separator"
import { Card, CardContent } from "@/components/ui/card"
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table"

const STATUS_VARIANT: Record<string, "default" | "secondary" | "destructive" | "outline" | "success" | "warning" | "info" | "purple"> = {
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

function FraudCell({ score }: { score: number | null }) {
  if (score == null) return <span className="text-muted-foreground text-xs">—</span>
  const pct = Math.round(score * 100)
  const color = pct >= 50 ? "text-red-600 font-semibold" : pct >= 15 ? "text-amber-600" : "text-green-600"
  return <span className={`text-xs ${color}`}>{pct}%</span>
}

function DeadlineCell({ deadline }: { deadline: string | null }) {
  if (!deadline) return <span className="text-muted-foreground text-xs">—</span>
  const hoursLeft = differenceInHours(new Date(deadline), new Date())
  const label = hoursLeft < 0
    ? "Overdue"
    : hoursLeft < 24
    ? `${hoursLeft}h left`
    : formatDistanceToNow(new Date(deadline), { addSuffix: true })
  const color = hoursLeft < 0
    ? "text-red-600 font-semibold flex items-center gap-1"
    : hoursLeft < 24
    ? "text-amber-600 font-medium"
    : "text-muted-foreground"
  return (
    <span className={`text-xs ${color}`}>
      {hoursLeft < 0 && <AlertTriangle className="h-3 w-3 inline mr-0.5" />}
      {label}
    </span>
  )
}

const columns: ColumnDef<Claim>[] = [
  {
    accessorKey: "id",
    header: "Claim ID",
    cell: ({ row }) => (
      <Link href={`/review/${row.original.id}`} className="font-mono text-xs text-primary hover:underline">
        {row.original.id.slice(0, 8)}…
      </Link>
    ),
  },
  {
    accessorKey: "status",
    header: ({ column }) => (
      <Button variant="ghost" size="sm" className="-ml-3 h-8" onClick={() => column.toggleSorting()}>
        Status <ArrowUpDown className="ml-1 h-3 w-3" />
      </Button>
    ),
    cell: ({ row }) => (
      <Badge variant={STATUS_VARIANT[row.original.status] ?? "secondary"}>
        {row.original.status.replace("_", " ")}
      </Badge>
    ),
  },
  {
    accessorKey: "claimant_name",
    header: ({ column }) => (
      <Button variant="ghost" size="sm" className="-ml-3 h-8" onClick={() => column.toggleSorting()}>
        Claimant <ArrowUpDown className="ml-1 h-3 w-3" />
      </Button>
    ),
    cell: ({ row }) => (
      <div>
        <div className="text-sm font-medium">{row.original.claimant_name}</div>
        <div className="text-xs text-muted-foreground">{row.original.policy_number}</div>
      </div>
    ),
  },
  {
    accessorKey: "claim_type",
    header: "Type",
    cell: ({ row }) => <Badge variant="outline">{row.original.claim_type}</Badge>,
  },
  {
    accessorKey: "claim_amount",
    header: ({ column }) => (
      <Button variant="ghost" size="sm" className="-ml-3 h-8" onClick={() => column.toggleSorting()}>
        Amount <ArrowUpDown className="ml-1 h-3 w-3" />
      </Button>
    ),
    cell: ({ row }) => (
      <span className="text-sm font-medium">
        ₹{row.original.claim_amount.toLocaleString("en-IN")}
      </span>
    ),
  },
  {
    accessorKey: "fraud_score",
    header: ({ column }) => (
      <Button variant="ghost" size="sm" className="-ml-3 h-8" onClick={() => column.toggleSorting()}>
        Fraud Risk <ArrowUpDown className="ml-1 h-3 w-3" />
      </Button>
    ),
    cell: ({ row }) => <FraudCell score={row.original.fraud_score} />,
  },
  {
    id: "deadline",
    header: "SLA Deadline",
    cell: () => <DeadlineCell deadline={null} />,
  },
  {
    id: "created_at",
    header: "Submitted",
    cell: ({ row }) => (
      <span className="text-xs text-muted-foreground">
        {formatDistanceToNow(new Date(row.original.created_at), { addSuffix: true })}
      </span>
    ),
  },
  {
    id: "actions",
    cell: ({ row }) => (
      <Button asChild variant="outline" size="sm">
        <Link href={`/review/${row.original.id}`}>Review</Link>
      </Button>
    ),
  },
]

export default function ReviewQueuePage() {
  const router = useRouter()
  const [sorting, setSorting] = useState<SortingState>([])
  const [globalFilter, setGlobalFilter] = useState("")

  const { data: claims, error, isLoading } = useSWR<Claim[]>(
    "/api/v1/review/queue",
    authFetcher<Claim[]>,
    { refreshInterval: 10_000 }
  )

  useEffect(() => {
    if (error?.message === "UNAUTHENTICATED") router.push("/login")
  }, [error, router])

  const table = useReactTable({
    data: claims ?? [],
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  })

  return (
    <div className="flex flex-col gap-6 p-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Review Queue</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Claims pending adjudicator decision — auto-refreshes every 10s
          </p>
        </div>
        {claims && (
          <Badge variant="warning" className="text-sm px-3 py-1">
            {claims.length} pending
          </Badge>
        )}
      </div>

      <Separator />

      {/* Search */}
      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-sm">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search by claimant, policy…"
            value={globalFilter}
            onChange={(e) => setGlobalFilter(e.target.value)}
            className="pl-8"
          />
        </div>
      </div>

      {/* Table */}
      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="space-y-3 p-4">
              {[...Array(5)].map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : error ? (
            <div className="p-8 text-center text-sm text-destructive">
              Failed to load queue: {(error as Error).message}
            </div>
          ) : !claims || claims.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <div className="rounded-full bg-muted p-4 mb-3">
                <Search className="h-6 w-6 text-muted-foreground" />
              </div>
              <p className="text-sm font-medium">No claims pending review</p>
              <p className="text-xs text-muted-foreground mt-1">
                The queue will update automatically when new claims arrive.
              </p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                {table.getHeaderGroups().map((hg) => (
                  <TableRow key={hg.id}>
                    {hg.headers.map((header) => (
                      <TableHead key={header.id}>
                        {header.isPlaceholder ? null : flexRender(header.column.columnDef.header, header.getContext())}
                      </TableHead>
                    ))}
                  </TableRow>
                ))}
              </TableHeader>
              <TableBody>
                {table.getRowModel().rows.map((row) => (
                  <TableRow key={row.id} className="cursor-pointer">
                    {row.getVisibleCells().map((cell) => (
                      <TableCell key={cell.id}>
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {table.getFilteredRowModel().rows.length > 0 && (
        <p className="text-xs text-muted-foreground">
          Showing {table.getFilteredRowModel().rows.length} of {claims?.length ?? 0} claims
        </p>
      )}
    </div>
  )
}
