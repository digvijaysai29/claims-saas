import type { AuditEntry } from '@/types/api';

interface ReasoningChainProps {
  /** Top-level claim reasoning steps accumulated by the pipeline */
  entries: string[];
  /** Full audit trail from individual agents */
  auditEntries?: AuditEntry[];
}

const FRAUD_KEYWORDS = ['fraud', 'signal', 'policy clause'];

function isFlaggedEntry(text: string): boolean {
  const lower = text.toLowerCase();
  return FRAUD_KEYWORDS.some((kw) => lower.includes(kw));
}

/**
 * Vertical timeline rendering each reasoning step.
 * Entries containing fraud signals or policy clause references receive
 * a yellow left border per IRDAI adjudicator review requirements.
 */
export function ReasoningChain({ entries, auditEntries = [] }: ReasoningChainProps) {
  return (
    <ol className="relative space-y-3 border-l border-gray-200 pl-4">
      {entries.map((entry, index) => {
        const flagged = isFlaggedEntry(entry);
        const matchingAudit = auditEntries.find((a) =>
          a.reasoning_chain.some((r) => r === entry)
        );

        return (
          <li
            key={index}
            className={`relative rounded-r-md py-2 pr-2 text-sm ${
              flagged
                ? 'border-l-4 border-yellow-500 pl-3 -ml-4 bg-yellow-50'
                : ''
            }`}
          >
            <div className="absolute -left-[1.35rem] mt-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-gray-300" />

            <div className="flex flex-wrap items-center gap-2 mb-1">
              {matchingAudit && (
                <AgentBadge agentName={matchingAudit.agent_name} />
              )}
              {matchingAudit && (
                <time className="text-xs text-gray-400">
                  {new Date(matchingAudit.created_at).toLocaleTimeString('en-IN', {
                    hour: '2-digit',
                    minute: '2-digit',
                    second: '2-digit',
                  })}
                </time>
              )}
              {flagged && (
                <span className="text-xs font-medium text-yellow-700">
                  ⚠ Flagged
                </span>
              )}
            </div>

            <p className="text-gray-700 leading-relaxed">{entry}</p>
          </li>
        );
      })}
    </ol>
  );
}

interface AgentBadgeProps {
  agentName: string;
}

function AgentBadge({ agentName }: AgentBadgeProps) {
  return (
    <span className="inline-flex items-center rounded-full bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700 ring-1 ring-inset ring-blue-600/20">
      {agentName}
    </span>
  );
}
