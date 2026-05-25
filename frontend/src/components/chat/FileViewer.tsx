import { useState, useEffect, useRef, useCallback } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/TextLayer.css';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import api from '../../api/client';
import { Spinner } from '../ui/Spinner';

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

interface FileViewerProps {
  isOpen: boolean;
  onClose: () => void;
  fileId: string;
  fileName: string;
  pageNumber?: number | null;
  highlightText?: string;
}

export function FileViewer({ isOpen, onClose, fileId, fileName, pageNumber, highlightText }: FileViewerProps) {
  const [fileData, setFileData] = useState<ArrayBuffer | null>(null);
  const [fileText, setFileText] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [numPages, setNumPages] = useState<number | null>(null);
  const highlightRef = useRef<HTMLDivElement>(null);
  const isPdf = fileName.toLowerCase().endsWith('.pdf');

  useEffect(() => {
    if (!isOpen) return;
    setFileData(null);
    setFileText(null);
    setNumPages(null);
    setPdfError(null);
    setLoading(true);

    api.get(`/files/${fileId}`, {
      responseType: isPdf ? 'arraybuffer' : 'text',
    }).then((res) => {
      if (res.status !== 200) {
        setFileText(`Server returned ${res.status}`);
        return;
      }
      if (isPdf) {
        setFileData(res.data);
      } else {
        setFileText(res.data as string);
      }
    }).catch((err) => {
      const status = err?.response?.status || err?.status || 'network';
      const rawData = err?.response?.data;
      let detail = err?.message || 'Unknown error';
      if (rawData) {
        try {
          const decoder = new TextDecoder('utf-8');
          const text = rawData instanceof ArrayBuffer ? decoder.decode(rawData) : String(rawData);
          const parsed = JSON.parse(text);
          detail = parsed.detail || detail;
        } catch {
          detail = String(rawData).substring(0, 200);
        }
      }
      setFileText(`Failed to load file (${status}): ${detail}`);
    }).finally(() => {
      setLoading(false);
    });
  }, [isOpen, fileId, isPdf]);

  const onDocumentLoadSuccess = useCallback(({ numPages: n }: { numPages: number }) => {
    setNumPages(n);
  }, []);

  useEffect(() => {
    if (!isPdf && highlightRef.current && highlightText) {
      highlightRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [fileText, isPdf, highlightText]);

  if (!isOpen) return null;

  const renderTextContent = () => {
    if (!fileText) return null;
    if (!highlightText) {
      return <pre className="whitespace-pre-wrap text-sm text-neutral-300 leading-relaxed font-sans">{fileText}</pre>;
    }

    const parts = fileText.split(highlightText);
    return (
      <pre className="whitespace-pre-wrap text-sm text-neutral-300 leading-relaxed font-sans">
        {parts.map((part, i) => (
          <span key={i}>
            {part}
            {i < parts.length - 1 && (
              <span ref={i === 0 ? highlightRef : undefined} className="bg-yellow-500/20 text-yellow-200 rounded px-0.5">
                {highlightText}
              </span>
            )}
          </span>
        ))}
      </pre>
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <div
        className="flex max-h-[85vh] w-full max-w-4xl flex-col rounded-2xl bg-neutral-900 border border-neutral-700 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-neutral-700 px-6 py-3 shrink-0">
          <h3 className="text-sm font-semibold text-neutral-200">{fileName}</h3>
          <div className="flex items-center gap-3">
            {isPdf && numPages && pageNumber && (
              <span className="text-xs text-neutral-500">
                Page {pageNumber} of {numPages}
              </span>
            )}
            {isPdf && (
              <a
                href={`/api/v1/files/${fileId}`}
                className="text-xs text-accent-400 hover:text-accent-300 underline"
              >
                Download
              </a>
            )}
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-800 hover:text-neutral-300 transition-colors"
            >
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-6">
          {loading && (
            <div className="flex justify-center py-20">
              <Spinner />
            </div>
          )}

          {!loading && isPdf && pdfError && (
            <div className="py-10 text-center text-sm text-red-400">{pdfError}</div>
          )}

          {!loading && isPdf && fileData && !pdfError && (
            <Document
              file={fileData}
              onLoadSuccess={onDocumentLoadSuccess}
              onLoadError={(err) => setPdfError(`Failed to render PDF: ${err?.message || err}`)}
              loading={<div className="flex justify-center py-20"><Spinner /></div>}
            >
              <Page
                pageNumber={pageNumber || 1}
                renderTextLayer
                renderAnnotationLayer
                width={Math.min(window.innerWidth - 80, 800)}
              />
            </Document>
          )}

          {!loading && !isPdf && (
            <div className="overflow-y-auto">
              {renderTextContent()}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
