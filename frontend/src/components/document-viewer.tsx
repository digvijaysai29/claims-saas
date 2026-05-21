"use client"

import { useState } from "react"
import { FileX, RefreshCw } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"

interface DocumentViewerProps {
  presignedUrl: string | null
}

export function DocumentViewer({ presignedUrl }: DocumentViewerProps) {
  const [isLoaded, setIsLoaded] = useState(false)
  const [retryKey, setRetryKey] = useState(0)

  if (!presignedUrl) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-muted-foreground p-6 text-center">
        <div className="rounded-full bg-muted p-3 mb-3">
          <FileX className="h-5 w-5" />
        </div>
        <p className="text-sm font-medium">Document unavailable</p>
        <p className="mt-1 text-xs text-muted-foreground">
          The supporting document could not be retrieved.
        </p>
        <Button
          variant="ghost"
          size="sm"
          className="mt-2 text-xs"
          onClick={() => setRetryKey((k) => k + 1)}
        >
          <RefreshCw className="mr-1.5 h-3 w-3" />
          Retry
        </Button>
      </div>
    )
  }

  return (
    <div className="relative" style={{ height: 480 }}>
      {!isLoaded && (
        <div className="absolute inset-0 p-4 space-y-3">
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      )}
      <iframe
        key={retryKey}
        src={presignedUrl}
        title="Claim supporting document"
        className="h-full w-full border-0"
        onLoad={() => setIsLoaded(true)}
      />
    </div>
  )
}
