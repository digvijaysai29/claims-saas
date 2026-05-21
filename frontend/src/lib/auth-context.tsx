"use client"

import React, { createContext, useContext, useEffect, useState } from "react"
import { getToken, setToken, clearToken, login as apiLogin } from "@/lib/api"

interface AuthUser {
  email: string
  insurerId: string
  role: string
}

interface AuthContextValue {
  user: AuthUser | null
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  isAuthenticated: false,
  login: async () => {},
  logout: () => {},
})

function parseJwt(token: string): AuthUser | null {
  try {
    const base64 = token.split(".")[1]
    const decoded = JSON.parse(atob(base64))
    return {
      email: decoded.sub ?? "",
      insurerId: decoded.insurer_id ?? "",
      role: decoded.role ?? "adjudicator",
    }
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)

  useEffect(() => {
    const token = getToken()
    if (token) setUser(parseJwt(token))
  }, [])

  const login = async (email: string, password: string) => {
    await apiLogin(email, password)
    const token = getToken()
    if (token) setUser(parseJwt(token))
  }

  const logout = () => {
    clearToken()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, isAuthenticated: !!user, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
