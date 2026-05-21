'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import useSWR from 'swr';
import { ClaimCard } from '@/components/claim-card';
import { authFetcher } from '@/lib/api';
import type { Claim } from '@/types/api';

export default function ReviewQueuePage() {
  const router = useRouter();
  const { data: claims, error, isLoading } = useSWR<Claim[]>(
    '/api/v1/review/queue',
    authFetcher<Claim[]>,
    { refreshInterval: 10_000 }
  );

  useEffect(() => {
    if (error?.message === 'UNAUTHENTICATED') {
      router.push('/login');
    }
  }, [error, router]);

  return (
    <main className="min-h-screen bg-gray-50">
      <div className="mx-auto max-w-5xl px-4 py-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold text-gray-900">
            Claim Review Queue
          </h1>
          <p className="mt-1 text-sm text-gray-500">
            Claims pending adjudicator decision — auto-refreshes every 10 s
          </p>
        </header>

        {isLoading && (
          <div className="space-y-4">
            {[...Array(3)].map((_, i) => (
              <div
                key={i}
                className="h-28 animate-pulse rounded-lg bg-gray-200"
              />
            ))}
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            Failed to load queue: {(error as Error).message}
          </div>
        )}

        {!isLoading && !error && claims && claims.length === 0 && (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-gray-300 bg-white py-16 text-center">
            <svg
              className="mb-3 h-10 w-10 text-gray-300"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={1.5}
                d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
              />
            </svg>
            <p className="text-sm font-medium text-gray-500">
              No claims pending review
            </p>
            <p className="mt-1 text-xs text-gray-400">
              The queue will update automatically when new claims arrive.
            </p>
          </div>
        )}

        {!isLoading && !error && claims && claims.length > 0 && (
          <div className="space-y-3">
            {claims.map((claim) => (
              <ClaimCard key={claim.id} claim={claim} />
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
