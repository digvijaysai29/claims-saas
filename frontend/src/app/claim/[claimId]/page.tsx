'use client';

import { useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import useSWR from 'swr';
import { authFetcher } from '@/lib/api';
import type { Claim, AuditEntry } from '@/types/api';

const PIPELINE_STAGES = [
  { agent: 'DocumentIngestionAgent', label: 'OCR & Ingestion',   icon: '📄' },
  { agent: 'ExtractionAgent',        label: 'Field Extraction',  icon: '🔍' },
  { agent: 'PolicyMatchAgent',       label: 'Policy Validation', icon: '📋' },
  { agent: 'FraudScoringAgent',      label: 'Fraud Scoring',     icon: '🛡️' },
  { agent: 'RecommendationAgent',    label: 'AI Recommendation', icon: '🤖' },
  { agent: 'HumanReviewAgent',       label: 'Review Queue',      icon: '👤' },
];

const TERMINAL = new Set(['PENDING_REVIEW', 'APPROVED', 'REJECTED', 'ESCALATED']);

function fraudColor(score: number | null) {
  if (score === null) return 'text-gray-400';
  if (score >= 0.75) return 'text-red-600 font-bold';
  if (score >= 0.4)  return 'text-yellow-600 font-semibold';
  return 'text-green-600 font-semibold';
}

export default function ClaimTrackerPage({ params }: { params: { claimId: string } }) {
  const router = useRouter();
  const { claimId } = params;

  const { data: claim, error: claimErr } = useSWR<Claim>(
    `/api/v1/claims/${claimId}`,
    authFetcher<Claim>,
    { refreshInterval: 3000 }
  );

  const { data: audit } = useSWR<AuditEntry[]>(
    `/api/v1/audit/?claim_id=${claimId}&limit=50`,
    authFetcher<AuditEntry[]>,
    { refreshInterval: 3000 }
  );

  const handleUnauth = useCallback(() => {
    if (claimErr?.message === 'UNAUTHENTICATED') router.push('/login');
  }, [claimErr, router]);
  useEffect(() => { handleUnauth(); }, [handleUnauth]);

  const byAgent = Object.fromEntries((audit ?? []).map((e) => [e.agent_name, e]));
  const doneCount = Object.keys(byAgent).length;
  const isDone = claim && TERMINAL.has(claim.status);

  return (
    <main className="min-h-screen bg-gray-50 py-10">
      <div className="mx-auto max-w-3xl px-4">

        {/* Header */}
        <div className="mb-6 flex items-start justify-between">
          <div>
            <h1 className="text-xl font-semibold text-gray-900">Pipeline Tracker</h1>
            <p className="mt-0.5 font-mono text-xs text-gray-400">{claimId}</p>
          </div>
          <div className="flex gap-3">
            <a href="/submit" className="text-sm text-blue-600 hover:underline">← New claim</a>
            {isDone && (
              <a href="/review" className="rounded-md bg-blue-600 px-3 py-1.5 text-sm text-white hover:bg-blue-700">
                Review queue →
              </a>
            )}
          </div>
        </div>

        {/* Claim summary bar */}
        {claim && (
          <div className="mb-5 grid grid-cols-2 gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm sm:grid-cols-4">
            <Stat label="Claimant" value={claim.claimant_name} />
            <Stat label="Amount" value={`₹${Number(claim.claim_amount).toLocaleString('en-IN')}`} />
            <Stat label="Type" value={claim.claim_type} />
            <Stat
              label="Fraud Score"
              value={claim.fraud_score !== null ? `${(Number(claim.fraud_score) * 100).toFixed(0)}%` : '—'}
              className={fraudColor(claim.fraud_score)}
            />
          </div>
        )}

        {/* Status row */}
        {claim && (
          <div className="mb-5 flex items-center gap-2">
            <span className="text-sm text-gray-500">Status:</span>
            <StatusPill status={claim.status} />
            {!isDone && (
              <span className="ml-1 flex items-center gap-1 text-xs text-gray-400">
                <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-blue-400" />
                Pipeline running…
              </span>
            )}
          </div>
        )}

        {/* Stage cards */}
        <div className="space-y-2">
          {PIPELINE_STAGES.map((stage, idx) => {
            const entry = byAgent[stage.agent];
            const running = !entry && !isDone && idx === doneCount;
            return (
              <StageCard
                key={stage.agent}
                icon={stage.icon}
                label={stage.label}
                done={Boolean(entry)}
                running={running}
                entry={entry}
              />
            );
          })}
        </div>

        {/* Full reasoning chain */}
        {claim?.reasoning_chain && claim.reasoning_chain.length > 0 && (
          <details className="mt-6 rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <summary className="cursor-pointer text-sm font-semibold text-gray-700">
              Full reasoning chain ({claim.reasoning_chain.length} steps)
            </summary>
            <ol className="mt-3 space-y-0.5 border-t border-gray-100 pt-3">
              {claim.reasoning_chain.map((step, i) => (
                <li key={i} className="font-mono text-xs leading-relaxed text-gray-500">{step}</li>
              ))}
            </ol>
          </details>
        )}
      </div>
    </main>
  );
}

function Stat({ label, value, className = 'font-semibold text-gray-900' }: {
  label: string; value: string; className?: string;
}) {
  return (
    <div>
      <p className="text-xs text-gray-500">{label}</p>
      <p className={`mt-0.5 text-sm ${className}`}>{value}</p>
    </div>
  );
}

function StatusPill({ status }: { status: string }) {
  const map: Record<string, string> = {
    SUBMITTED: 'bg-gray-100 text-gray-700',
    INGESTING: 'bg-blue-100 text-blue-700',
    EXTRACTED: 'bg-indigo-100 text-indigo-700',
    SCORED: 'bg-purple-100 text-purple-700',
    RECOMMENDED: 'bg-yellow-100 text-yellow-700',
    PENDING_REVIEW: 'bg-orange-100 text-orange-700',
    APPROVED: 'bg-green-100 text-green-700',
    REJECTED: 'bg-red-100 text-red-700',
    ESCALATED: 'bg-pink-100 text-pink-700',
  };
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${map[status] ?? 'bg-gray-100 text-gray-700'}`}>
      {status}
    </span>
  );
}

function StageCard({ icon, label, done, running, entry }: {
  icon: string; label: string; done: boolean; running: boolean; entry?: AuditEntry;
}) {
  const bg = done ? 'border-green-200 bg-green-50' : running ? 'border-blue-200 bg-blue-50' : 'border-gray-100 bg-white';
  return (
    <details open={done} className={`rounded-xl border p-4 shadow-sm ${bg}`}>
      <summary className="flex cursor-pointer list-none items-center gap-3">
        <span className="text-lg">{icon}</span>
        <span className="flex-1 text-sm font-medium text-gray-800">{label}</span>
        {done    && <span className="text-xs font-medium text-green-600">✓ Done</span>}
        {running && <span className="flex items-center gap-1 text-xs text-blue-600"><span className="h-2 w-2 animate-pulse rounded-full bg-blue-500 inline-block" /> Running</span>}
        {!done && !running && <span className="text-xs text-gray-400">Pending</span>}
      </summary>

      {entry && (
        <div className="mt-3 space-y-2 border-t border-gray-200 pt-3">
          {Object.keys(entry.output_snapshot).length > 0 && (
            <div className="flex flex-wrap gap-2">
              {Object.entries(entry.output_snapshot).map(([k, v]) => (
                <span key={k} className="rounded-md border border-gray-200 bg-white px-2 py-0.5 text-xs">
                  <span className="text-gray-400">{k}:</span>{' '}
                  <span className="font-medium text-gray-800">
                    {typeof v === 'number' ? v.toFixed(2) : String(v).slice(0, 80)}
                  </span>
                </span>
              ))}
            </div>
          )}
          <ol className="space-y-0.5">
            {entry.reasoning_chain.map((step, i) => (
              <li key={i} className="font-mono text-xs leading-relaxed text-gray-500">{step}</li>
            ))}
          </ol>
        </div>
      )}
    </details>
  );
}
