"use client"

import { usePathname } from "next/navigation"
import { AuthProvider } from "@/lib/auth-context"
import { AppSidebar } from "@/components/app-sidebar"
import { TooltipProvider } from "@/components/ui/tooltip"

const NO_SIDEBAR_PATHS = ["/login"]

export function ClientLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const showSidebar = !NO_SIDEBAR_PATHS.includes(pathname)

  return (
    <AuthProvider>
      <TooltipProvider>
        {showSidebar ? (
          <div className="flex h-screen overflow-hidden bg-background">
            <AppSidebar />
            <div className="flex flex-1 flex-col overflow-hidden">
              <main className="flex-1 overflow-y-auto">
                {children}
              </main>
            </div>
          </div>
        ) : (
          <div className="min-h-screen bg-background">{children}</div>
        )}
      </TooltipProvider>
    </AuthProvider>
  )
}
