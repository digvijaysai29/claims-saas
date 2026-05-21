'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { getToken } from '@/lib/api';

const CLAIM_TYPES = ['HEALTH', 'MOTOR', 'PROPERTY'] as const;

const SAMPLE_BILLS = [
  {
    label: 'Apollo Hospitals — discharge image',
    url: 'https://www.w3.org/WAI/WCAG21/Techniques/pdf/img/table-word.jpg',
    amount: 280000,
  },
  {
    label: 'Sample PDF bill',
    url: 'https://www.africau.edu/images/default/sample.pdf',
    amount: 145000,
  },
];

export default function SubmitPage() {
  const router = useRouter();
  const [form, setForm] = useState({
    claimant_name: 'Ravi Kumar',
    claimant_phone: '+919876543210',
    policy_number: 'POL-2024-001',
    claim_type: 'HEALTH' as (typeof CLAIM_TYPES)[number],
    claim_amount: '180000',
    source_url: '',
  });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  function set(field: string, value: string) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    const token = getToken();
    if (!token) { router.push('/login'); return; }

    setSubmitting(true);
    try {
      const res = await fetch('/api/v1/claims/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          policy_number: form.policy_number,
          claimant_name: form.claimant_name,
          claimant_phone: form.claimant_phone,
          claim_type: form.claim_type,
          claim_amount: parseFloat(form.claim_amount),
          source_url: form.source_url || null,
        }),
      });
      if (res.status === 401) { router.push('/login'); return; }
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error((body as { detail?: string }).detail ?? `HTTP ${res.status}`);
      }
      const claim = await res.json() as { id: string };
      router.push(`/claim/${claim.id}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-gray-50 py-10">
      <div className="mx-auto max-w-2xl px-4">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-gray-900">Submit a Claim</h1>
            <p className="mt-1 text-sm text-gray-500">
              Paste a public medical bill URL — Sarvam Vision will OCR it and run the full AI pipeline.
            </p>
          </div>
          <a href="/review" className="text-sm text-blue-600 hover:underline">View queue →</a>
        </div>

        <div className="mb-5 rounded-lg border border-blue-100 bg-blue-50 p-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-blue-700">Quick-load a sample bill</p>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_BILLS.map((s) => (
              <button
                key={s.url}
                type="button"
                onClick={() => setForm((f) => ({ ...f, source_url: s.url, claim_amount: String(s.amount) }))}
                className="rounded-md border border-blue-200 bg-white px-3 py-1.5 text-xs text-blue-700 hover:bg-blue-100"
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700" htmlFor="source_url">
              Medical Bill URL <span className="text-gray-400">(image or PDF)</span>
            </label>
            <input
              id="source_url"
              type="url"
              value={form.source_url}
              onChange={(e) => set('source_url', e.target.value)}
              placeholder="https://hospital.example.com/bill.pdf"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700" htmlFor="claimant_name">Claimant Name</label>
              <input id="claimant_name" required value={form.claimant_name} onChange={(e) => set('claimant_name', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700" htmlFor="claimant_phone">Phone</label>
              <input id="claimant_phone" required value={form.claimant_phone} onChange={(e) => set('claimant_phone', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700" htmlFor="policy_number">Policy Number</label>
              <input id="policy_number" required value={form.policy_number} onChange={(e) => set('policy_number', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700" htmlFor="claim_type">Claim Type</label>
              <select id="claim_type" value={form.claim_type} onChange={(e) => set('claim_type', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                {CLAIM_TYPES.map((t) => <option key={t}>{t}</option>)}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700" htmlFor="claim_amount">Claim Amount (₹)</label>
            <input id="claim_amount" type="number" required min="1" value={form.claim_amount}
              onChange={(e) => set('claim_amount', e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
          </div>

          {error && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
          )}

          <button type="submit" disabled={submitting}
            className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">
            {submitting ? 'Submitting…' : 'Submit Claim & Run Pipeline'}
          </button>
        </form>
      </div>
    </main>
  );
}
