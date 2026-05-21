import Link from 'next/link';
import { formatDistanceToNow } from 'date-fns';
import type { Claim } from '@/types/api';
import { FraudScoreBadge } from './fraud-score-badge';

interface ClaimCardProps {
  claim: Claim;
}

const STATUS_CLASSES: Record<Claim['status'], string> = {
  SUBMITTED: 'bg-blue-50 text-blue-700 ring-blue-600/20',
  INGESTING: 'bg-blue-50 text-blue-700 ring-blue-600/20',
  EXTRACTED: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  SCORED: 'bg-purple-50 text-purple-700 ring-purple-600/20',
  RECOMMENDED: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  PENDING_REVIEW: 'bg-yellow-50 text-yellow-700 ring-yellow-600/20',
  APPROVED: 'bg-green-50 text-green-700 ring-green-600/20',
  STP_APPROVED: 'bg-teal-50 text-teal-700 ring-teal-600/20',
  REJECTED: 'bg-red-50 text-red-700 ring-red-600/20',
  ESCALATED: 'bg-orange-50 text-orange-700 ring-orange-600/20',
};

/**
 * Summary card for a single claim displayed in the review queue list.
 */
export function ClaimCard({ claim }: ClaimCardProps) {
  const truncatedId = `${claim.id.slice(0, 8)}…`;
  const formattedAmount = `₹${claim.claim_amount.toLocaleString('en-IN')}`;
  const relativeTime = formatDistanceToNow(new Date(claim.created_at), {
    addSuffix: true,
  });

  return (
    <Link
      href={`/review/${claim.id}`}
      className="block rounded-lg border border-gray-200 bg-white p-4 shadow-sm transition-shadow hover:shadow-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-mono text-xs text-gray-400">{truncatedId}</span>
            <span
              className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_CLASSES[claim.status]}`}
            >
              {claim.status.replace('_', ' ')}
            </span>
            <span className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600">
              {claim.claim_type}
            </span>
          </div>
          <p className="mt-1 truncate text-sm font-medium text-gray-900">
            {claim.claimant_name}
          </p>
          <p className="mt-0.5 text-xs text-gray-500">{relativeTime}</p>
        </div>

        <div className="flex flex-col items-end gap-2 shrink-0">
          <span className="text-sm font-semibold text-gray-900">
            {formattedAmount}
          </span>
          {claim.fraud_score != null && (
            <FraudScoreBadge score={claim.fraud_score} compact />
          )}
        </div>
      </div>
    </Link>
  );
}
