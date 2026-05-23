import type { Citation } from '../../types';

interface CitationCardProps {
  citation: Citation;
}

export function CitationCard({ citation }: CitationCardProps) {
  return (
    <div className="rounded-lg border border-neutral-700/50 bg-neutral-800/30 p-3 text-xs">
      <div className="mb-1 flex items-center gap-2">
        <svg className="h-3.5 w-3.5 text-accent-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        <span className="font-medium text-neutral-300">{citation.source_file}</span>
        {citation.legal_unit && (
          <span className="text-neutral-500">{citation.legal_unit}</span>
        )}
      </div>
      <p className="leading-relaxed text-neutral-400 line-clamp-3">{citation.chunk_text}</p>
    </div>
  );
}
