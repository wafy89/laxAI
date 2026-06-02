import { NavLink } from 'react-router-dom';
import { clsx } from 'clsx';
import { useAuth } from '../../contexts/AuthContext';

const navItems = [
  {
    to: '/chat',
    label: 'Chat',
    icon: (
      <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
      </svg>
    ),
  },
  {
    to: '/saved-info',
    label: 'Saved Info',
    icon: (
      <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
      </svg>
    ),
  },
  {
    to: '/admin',
    label: 'Admin',
    icon: (
      <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
      </svg>
    ),
  },
];

export function Sidebar() {
  const { user, logout } = useAuth();

  return (
    <aside className="flex h-full w-16 flex-col items-center border-r border-neutral-800 bg-neutral-950 py-4 md:w-64 md:items-stretch md:px-4">
      <div className="mb-8 flex items-center justify-center gap-3 md:justify-start md:px-2">
        <div className="flex h-9 w-9 animate-logo-stack items-center justify-center rounded-lg bg-gradient-to-br from-brand-500 to-accent-500 shadow-lg shadow-brand-600/30">
          <svg className="h-5 w-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5}>
            <path d="M12 2L2 7l10 5 10-5-10-5z" className="animate-logo-path-1" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M2 17l10 5 10-5" className="animate-logo-path-2" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M2 12l10 5 10-5" className="animate-logo-path-3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <span className="hidden text-base font-semibold tracking-tight md:block">
          <span className="bg-gradient-to-r from-brand-400 to-accent-400 bg-clip-text text-transparent bg-[length:200%_auto] animate-gradient">LexAI</span>
        </span>
      </div>

      <nav className="flex flex-col items-center gap-1 md:items-stretch">
        {navItems.filter((item) => item.to !== '/admin' || user?.role === 'admin').map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              clsx(
                'flex items-center justify-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150',
                'md:justify-start',
                isActive
                  ? 'bg-gradient-to-r from-brand-600/20 to-accent-600/20 text-accent-400'
                  : 'text-neutral-500 hover:bg-neutral-800 hover:text-neutral-200',
              )
            }
          >
            {item.icon}
            <span className="hidden md:inline">{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto flex flex-col items-center gap-3 md:items-stretch">
        <div className="hidden border-t border-neutral-800 pt-3 md:block">
          <p className="truncate px-3 text-xs text-neutral-500">{user?.email}</p>
          <p className="truncate px-3 text-xs text-neutral-600 capitalize">{user?.role}</p>
        </div>
        <button
          onClick={logout}
          className="flex items-center justify-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-neutral-500 transition-all duration-150 hover:bg-neutral-800 hover:text-red-400 md:justify-start"
          title="Logout"
        >
          <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
          </svg>
          <span className="hidden md:inline">Logout</span>
        </button>
      </div>
    </aside>
  );
}
