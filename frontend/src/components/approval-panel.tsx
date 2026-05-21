'use client';

import { useState } from 'react';
import type { ReviewDecision } from '@/types/api';

interface ApprovalPanelProps {
  claimId: string;
}

type DecisionType = ReviewDecision['decision'];
type FeedbackState =
  | { status: 'idle' }
  | { status: 'submitting' }
  | { status: 'success'; message: string }
  | { status: 'error'; message: string };

/**
 * Adjudicator action panel — Approve / Reject / Escalate with notes textarea.
 * All three buttons disable immediately on first click (optimistic UI).
 * POSTs to /api/v1/review/{claimId}/decision and shows inline feedback.
 */
export function ApprovalPanel({ claimId }: ApprovalPanelProps) {
  const [notes, setNotes] = useState('');
  const [feedback, setFeedback] = useState<FeedbackState>({ status: 'idle' });

  const isDisabled = feedback.status === 'submitting' || feedback.status === 'success';

  async function handleDecision(decision: DecisionType) {
    if (isDisabled) return;

    setFeedback({ status: 'submitting' });

    const body: ReviewDecision = {
      decision,
      notes,
      adjudicator_id: 'current-user',
    };

    try {
      const res = await fetch(`/api/v1/review/${claimId}/decision`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(
          (errorData as { detail?: string }).detail ?? `HTTP ${res.status}`
        );
      }

      setFeedback({
        status: 'success',
        message: `Claim ${decision.toLowerCase()} successfully.`,
      });
    } catch (err) {
      setFeedback({
        status: 'error',
        message: (err as Error).message ?? 'Unexpected error. Please try again.',
      });
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <label
          htmlFor="decision-notes"
          className="block text-xs font-medium text-gray-600 mb-1"
        >
          Notes (optional)
        </label>
        <textarea
          id="decision-notes"
          rows={3}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          disabled={isDisabled}
          placeholder="Add adjudicator notes, policy references, or rationale…"
          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 placeholder-gray-400 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 disabled:cursor-not-allowed disabled:bg-gray-50 disabled:text-gray-400"
        />
      </div>

      <div className="flex gap-2">
        <DecisionButton
          label="Approve"
          colorClass="bg-green-600 hover:bg-green-700 focus:ring-green-500"
          disabled={isDisabled}
          onClick={() => handleDecision('APPROVED')}
        />
        <DecisionButton
          label="Reject"
          colorClass="bg-red-600 hover:bg-red-700 focus:ring-red-500"
          disabled={isDisabled}
          onClick={() => handleDecision('REJECTED')}
        />
        <DecisionButton
          label="Escalate"
          colorClass="bg-amber-500 hover:bg-amber-600 focus:ring-amber-400"
          disabled={isDisabled}
          onClick={() => handleDecision('ESCALATED')}
        />
      </div>

      {feedback.status === 'success' && (
        <div className="rounded-md bg-green-50 border border-green-200 px-3 py-2 text-sm text-green-700">
          {feedback.message}
        </div>
      )}

      {feedback.status === 'error' && (
        <div className="rounded-md bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
          <span className="font-medium">Error: </span>
          {feedback.message}
          <button
            onClick={() => setFeedback({ status: 'idle' })}
            className="ml-2 underline hover:no-underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {feedback.status === 'submitting' && (
        <p className="text-xs text-gray-500">Submitting decision…</p>
      )}
    </div>
  );
}

interface DecisionButtonProps {
  label: string;
  colorClass: string;
  disabled: boolean;
  onClick: () => void;
}

function DecisionButton({ label, colorClass, disabled, onClick }: DecisionButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={`flex-1 rounded-md px-3 py-2 text-sm font-semibold text-white shadow-sm transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${colorClass}`}
    >
      {label}
    </button>
  );
}
