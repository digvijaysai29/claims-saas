import { notFound } from 'next/navigation';
import type { Claim, AuditEntry } from '@/types/api';
import { FraudScoreBadge } from '@/components/fraud-score-badge';
import { ReasoningChain } from '@/components/reasoning-chain';
import { DocumentViewer } from '@/components/document-viewer';
import { ApprovalPanel } from '@/components/approval-panel';

interface ClaimDetailPageProps {
  params: { claimId: string };
}

interface ClaimDetailData {
  claim: Claim;
  presignedUrl: string | null;
}

async function fetchClaimDetail(claimId: string): Promise<ClaimDetailData> {
  const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';

  const [claimRes, docsRes] = await Promise.all([
    fetch(`${base}/api/v1/review/${claimId}`, { cache: 'no-store' }),
    fetch(`${base}/api/v1/documents/claim/${claimId}/primary-url`, {
      cache: 'no-store',
    }),
  ]);

  if (claimRes.status === 404) notFound();
  if (!claimRes.ok) throw new Error(`Failed to fetch claim: ${claimRes.status}`);

  const claim = (await claimRes.json()) as Claim;
  const presignedUrl = docsRes.ok
    ? ((await docsRes.json()) as { url: string }).url
    : null;

  return { claim, presignedUrl };
}

async function fetchAuditTrail(claimId: string): Promise<AuditEntry[]> {
  const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
  const res = await fetch(`${base}/api/v1/audit/${claimId}`, {
    cache: 'no-store',
  });
  if (!res.ok) return [];
  return res.json() as Promise<AuditEntry[]>;
}

/**
 * Server Component — fetches claim + audit trail server-side.
 * Renders a 60/40 split layout for adjudicator review.
 */
export default async function ClaimDetailPage({
  params,
}: ClaimDetailPageProps) {
  const [{ claim, presignedUrl }, auditEntries] = await Promise.all([
    fetchClaimDetail(params.claimId),
    fetchAuditTrail(params.claimId),
  ]);

  const formattedAmount = `₹${claim.claim_amount.toLocaleString('en-IN')}`;
  const formattedApproved =
    claim.approved_amount != null
      ? `₹${claim.approved_amount.toLocaleString('en-IN')}`
      : '—';

  return (
    <main className="min-h-screen bg-gray-50">
      <div className="mx-auto max-w-7xl px-4 py-6">
        <nav className="mb-4 text-sm text-gray-500">
          <a href="/review" className="hover:text-gray-700">
            ← Review Queue
          </a>
        </nav>

        <h1 className="mb-6 text-xl font-semibold text-gray-900">
          Claim{' '}
          <span className="font-mono text-base">
            {claim.id.slice(0, 8)}…
          </span>
        </h1>

        <div className="flex gap-6">
          {/* Left panel — 60 % */}
          <section className="w-3/5 space-y-6">
            {/* Extracted fields */}
            <div className="rounded-lg border bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-600">
                Claim Details
              </h2>
              <table className="w-full text-sm">
                <tbody className="divide-y divide-gray-100">
                  <FieldRow label="Claim ID" value={claim.id} mono />
                  <FieldRow label="Claimant" value={claim.claimant_name} />
                  <FieldRow label="Phone" value={claim.claimant_phone} />
                  <FieldRow label="Policy Number" value={claim.policy_number} mono />
                  <FieldRow label="Type" value={claim.claim_type} />
                  <FieldRow label="Claimed Amount" value={formattedAmount} />
                  <FieldRow label="Approved Amount" value={formattedApproved} />
                  <FieldRow label="Status" value={claim.status} />
                </tbody>
              </table>
            </div>

            {/* Fraud score */}
            <div className="rounded-lg border bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-600">
                Fraud Assessment
              </h2>
              {claim.fraud_score != null ? (
                <FraudScoreBadge score={claim.fraud_score} />
              ) : (
                <span className="text-sm text-gray-400">Not yet scored</span>
              )}
            </div>

            {/* Reasoning chain */}
            <div className="rounded-lg border bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-600">
                Pipeline Reasoning
              </h2>
              {claim.reasoning_chain.length > 0 ? (
                <ReasoningChain entries={claim.reasoning_chain} auditEntries={auditEntries} />
              ) : (
                <p className="text-sm text-gray-400">No reasoning chain available yet.</p>
              )}
            </div>
          </section>

          {/* Right panel — 40 % */}
          <section className="w-2/5 space-y-6">
            <div className="rounded-lg border bg-white shadow-sm overflow-hidden">
              <h2 className="px-5 py-3 text-sm font-semibold uppercase tracking-wide text-gray-600 border-b">
                Supporting Document
              </h2>
              <DocumentViewer presignedUrl={presignedUrl} />
            </div>

            <div className="rounded-lg border bg-white p-5 shadow-sm">
              <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-gray-600">
                Decision
              </h2>
              <ApprovalPanel claimId={claim.id} />
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}

interface FieldRowProps {
  label: string;
  value: string;
  mono?: boolean;
}

function FieldRow({ label, value, mono = false }: FieldRowProps) {
  return (
    <tr>
      <td className="py-2 pr-4 font-medium text-gray-500 w-36">{label}</td>
      <td className={`py-2 text-gray-900 ${mono ? 'font-mono text-xs' : ''}`}>
        {value}
      </td>
    </tr>
  );
}
