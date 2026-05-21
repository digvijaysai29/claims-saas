import Link from 'next/link';

export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-gray-50 p-8">
      <div className="w-full max-w-sm text-center">
        <h1 className="mb-1 text-2xl font-semibold text-gray-900">Claims SaaS</h1>
        <p className="mb-8 text-sm text-gray-500">IRDAI-compliant AI claims automation</p>
        <div className="space-y-3">
          <Link href="/submit"
            className="block w-full rounded-lg bg-blue-600 px-4 py-3 text-sm font-medium text-white hover:bg-blue-700">
            Submit a Claim
          </Link>
          <Link href="/review"
            className="block w-full rounded-lg border border-gray-300 bg-white px-4 py-3 text-sm font-medium text-gray-700 hover:bg-gray-50">
            Adjudicator Queue
          </Link>
        </div>
      </div>
    </main>
  );
}
