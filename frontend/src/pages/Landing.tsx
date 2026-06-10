import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

export function Landing() {
  const { user } = useAuth();

  return (
    <div className="flex min-h-screen flex-col bg-neutral-950 text-neutral-100">
      <header className="border-b border-neutral-800 px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <span className="text-lg font-semibold tracking-tight">LexAI</span>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/chat"
                className="rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-500 transition-colors"
              >
                Go to Chat
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg px-4 py-2 text-sm font-medium text-neutral-300 hover:text-white hover:bg-neutral-800 transition-colors"
                >
                  Log in
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-500 transition-colors"
                >
                  Get started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-6 text-center">
        <div className="max-w-2xl">
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            German Legal Guidance,
            <br />
            <span className="text-accent-400">Powered by AI</span>
          </h1>
          <p className="mt-6 text-lg leading-relaxed text-neutral-400">
            Upload legal documents, ask questions about German law, residency, and
            visas, and get AI-powered answers with citations from verified sources.
            Your personal legal assistant, available anytime.
          </p>

          {!user && (
            <div className="mt-8 flex items-center justify-center gap-4">
              <Link
                to="/register"
                className="rounded-xl bg-accent-600 px-6 py-3 text-base font-medium text-white hover:bg-accent-500 transition-colors"
              >
                Create free account
              </Link>
              <Link
                to="/login"
                className="rounded-xl border border-neutral-700 px-6 py-3 text-base font-medium text-neutral-300 hover:bg-neutral-800 transition-colors"
              >
                Log in
              </Link>
            </div>
          )}
        </div>

        <div className="mt-20 grid max-w-3xl gap-8 sm:grid-cols-3">
          <div className="rounded-xl border border-neutral-800 p-6 text-left">
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-accent-800/30 text-accent-400">
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
            </div>
            <h3 className="text-sm font-semibold">Upload Documents</h3>
            <p className="mt-2 text-sm leading-relaxed text-neutral-500">
              Upload PDFs and text files. The system automatically analyzes and indexes them for instant retrieval.
            </p>
          </div>

          <div className="rounded-xl border border-neutral-800 p-6 text-left">
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-accent-800/30 text-accent-400">
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
              </svg>
            </div>
            <h3 className="text-sm font-semibold">Ask Anything</h3>
            <p className="mt-2 text-sm leading-relaxed text-neutral-500">
              Ask about German law, residency permits, family reunification, naturalization, and more.
            </p>
          </div>

          <div className="rounded-xl border border-neutral-800 p-6 text-left">
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-accent-800/30 text-accent-400">
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
              </svg>
            </div>
            <h3 className="text-sm font-semibold">Verified Sources</h3>
            <p className="mt-2 text-sm leading-relaxed text-neutral-500">
              Every answer includes citations from the documents you upload, so you can verify the information yourself.
            </p>
          </div>
        </div>
      </main>

      <footer className="border-t border-neutral-800 px-6 py-4 text-center text-xs text-neutral-600">
        LexAI may make mistakes. Verify critical legal information.
      </footer>
    </div>
  );
}
