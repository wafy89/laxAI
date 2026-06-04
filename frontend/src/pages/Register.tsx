import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Card, CardContent } from '../components/ui/Card';
import { useAuth } from '../contexts/AuthContext';

export function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await register({ email, password, full_name: fullName || undefined });
      navigate('/chat');
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Registration failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#faf9f7] p-4 dark:bg-neutral-950">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-600 to-cyan-500 shadow-lg shadow-cyan-600/30">
            <svg className="h-6 w-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5}>
              <path d="M12 2L2 7l10 5 10-5-10-5z" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M2 17l10 5 10-5" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M2 12l10 5 10-5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </div>
          <h1 className="text-2xl font-bold text-[#3a3a3a] dark:text-neutral-100">Create account</h1>
          <p className="mt-1 text-sm text-neutral-500">Get started with LexAI</p>
        </div>

        <Card>
          <CardContent className="p-6">
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-600 dark:border-red-800/50 dark:bg-red-900/20 dark:text-red-400">
                  {error}
                </div>
              )}
              <Input
                label="Full name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="John Doe"
                autoComplete="name"
              />
              <Input
                label="Email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                required
                autoComplete="email"
              />
              <Input
                label="Password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                autoComplete="new-password"
                minLength={6}
              />
              <Button type="submit" loading={loading} className="w-full">
                Create account
              </Button>
            </form>
          </CardContent>
        </Card>

        <p className="mt-6 text-center text-sm text-[#6b6b6b]">
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-accent-600 hover:text-accent-500 dark:text-accent-400 dark:hover:text-accent-300 transition-colors">
            Sign in
          </Link>
        </p>

        <div className="mt-6 space-y-3 rounded-lg border border-[#e8e6e1] bg-[#f5f4f1] px-4 py-3 text-[11px] leading-relaxed text-[#6b6b6b] dark:border-neutral-800 dark:bg-neutral-900/50">
          <p>
            <strong className="text-[#5a5a5a] dark:text-neutral-400">Privacy:</strong> Your chats are private by default — only you can see them.
            Each session has a <strong className="text-neutral-400">Public/Private</strong> toggle. In Private mode, your
            conversation history is automatically cleared after 1 hour of inactivity. You can switch back to Public anytime
            to keep your data.
          </p>
          <p>
            <strong className="text-[#5a5a5a] dark:text-neutral-400">Disclaimer:</strong> This AI assistant may produce incorrect or
            misleading responses. Always verify critical information with a qualified professional. This service does
            not provide legal advice.
          </p>
        </div>
      </div>
    </div>
  );
}
