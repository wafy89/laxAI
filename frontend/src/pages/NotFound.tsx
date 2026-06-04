import { Link } from 'react-router-dom';
import { Button } from '../components/ui/Button';

export function NotFound() {
  return (
    <div className="flex h-full items-center justify-center">
      <div className="text-center">
        <h1 className="text-6xl font-bold text-[#9a948c]">404</h1>
        <p className="mt-4 text-lg text-[#b0aaa2] dark:text-neutral-400">Page not found</p>
        <Link to="/chat">
          <Button className="mt-6">
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Back to Chat
          </Button>
        </Link>
      </div>
    </div>
  );
}
