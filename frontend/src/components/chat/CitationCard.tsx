import type { Citation } from '../../types';

interface CitationCardProps {
  citation: Citation;
  onView?: (citation: Citation) => void;
}

export function CitationCard({ citation, onView }: CitationCardProps) {
  return (
    <div className="rounded-lg border border-neutral-700/50 bg-neutral-800/30 p-3 text-xs">
      <div className="mb-1 flex items-center gap-2">
        <svg className="h-3.5 w-3.5 text-accent-400 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        <span className="font-medium text-neutral-300 truncate">{citation.source_file}</span>
        {citation.page_number && (
          <span className="text-neutral-500 shrink-0">p.{citation.page_number}</span>
        )}
        {citation.legal_unit && (
          <span className="text-neutral-500 shrink-0">{citation.legal_unit}</span>
        )}
      </div>

      <div className="flex items-end gap-2">
        <p className="flex-1 leading-relaxed text-neutral-400 line-clamp-3 min-w-0">{citation.chunk_text}</p>
        <div className="flex items-center gap-1.5 shrink-0">
          {onView && citation.file_id && (
            <button
              onClick={() => onView(citation)}
              className="text-accent-400 hover:text-accent-300 underline whitespace-nowrap"
            >
              View
            </button>
          )}
          {citation.download_url && (
            <a
              href={citation.download_url}
              className="text-accent-400 hover:text-accent-300 underline whitespace-nowrap"
            >
              Download
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
