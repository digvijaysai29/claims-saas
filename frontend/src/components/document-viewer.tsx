'use client';

import { useState } from 'react';

interface DocumentViewerProps {
  presignedUrl: string | null;
}

/**
 * Renders a PDF document via an <iframe> pointing at an S3 presigned URL.
 * Shows a loading skeleton while the URL is being fetched and a retry
 * fallback when no URL is available.
 */
export function DocumentViewer({ presignedUrl }: DocumentViewerProps) {
  const [isLoaded, setIsLoaded] = useState(false);
  const [retryKey, setRetryKey] = useState(0);

  if (!presignedUrl) {
    return (
      <div className="flex flex-col items-center justify-center h-64 bg-gray-50 text-gray-500 p-6 text-center">
        <svg
          className="mb-3 h-8 w-8 text-gray-300"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.5}
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
        <p className="text-sm font-medium">Document unavailable</p>
        <p className="mt-1 text-xs text-gray-400">
          The supporting document could not be retrieved.
        </p>
        <button
          onClick={() => setRetryKey((k) => k + 1)}
          className="mt-3 text-xs text-blue-600 hover:text-blue-700 hover:underline"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="relative" style={{ height: '480px' }}>
      {!isLoaded && (
        <div className="absolute inset-0 flex items-center justify-center bg-gray-100 animate-pulse">
          <span className="text-xs text-gray-400">Loading document…</span>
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
  );
}
