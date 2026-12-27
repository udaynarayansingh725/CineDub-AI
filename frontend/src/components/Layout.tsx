import { Film, History, LayoutDashboard, LogOut, Shield, Upload, User, CreditCard } from 'lucide-react';
import { useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  const navItems = user
    ? [
        { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
        { to: '/upload', label: 'Upload', icon: Upload },
        { to: '/history', label: 'History', icon: History },
        { to: '/pricing', label: 'Pricing', icon: CreditCard },
        { to: '/profile', label: 'Profile', icon: User },
        ...(user.role === 'admin' ? [{ to: '/admin', label: 'Admin', icon: Shield }] : []),
      ]
    : [{ to: '/pricing', label: 'Pricing', icon: CreditCard }];

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-[#05070f]/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5 text-white">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-blue-600 shadow-lg shadow-violet-900/40">
              <Film className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-extrabold tracking-tight">CineDub</span>
              <span className="ml-1 rounded bg-violet-500/20 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-violet-300">
                AI
              </span>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                    active
                      ? 'bg-violet-600/20 text-violet-200'
                      : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="flex shrink-0 items-center gap-2 whitespace-nowrap">
            {user ? (
              <>
                <span className="hidden text-xs text-slate-400 lg:inline">{user.full_name}</span>
                <button
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                  className="btn-secondary !px-3 !py-1.5 text-xs whitespace-nowrap"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign out
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn-secondary !px-4 !py-1.5 text-xs">
                  Log in
                </Link>
                <Link to="/register" className="btn-primary !px-4 !py-1.5 text-xs">
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">{children}</main>

      <footer className="border-t border-slate-800/70 py-6 text-center text-xs text-slate-500">
        CineDub AI — Original video quality preserved via lossless stream copy wherever compatible.
      </footer>
    </div>
  );
}
