import { BrowserRouter, Routes, Route, NavLink, Navigate, useNavigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import OverviewPage from './pages/OverviewPage';
import EngagementPage from './pages/EngagementPage';
import GrowthPage from './pages/GrowthPage';
import RetentionPage from './pages/RetentionPage';
import ContentPage from './pages/ContentPage';
import CentralityPage from './pages/CentralityPage';
import LoginPage from './pages/LoginPage';

const qc = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000 } } });

const navClass = ({ isActive }: { isActive: boolean }) =>
  `block px-4 py-2.5 rounded-lg text-sm font-medium transition-colors ${
    isActive ? 'bg-blue-600 text-white' : 'text-gray-600 hover:bg-gray-100'
  }`;

function Sidebar() {
  const navigate = useNavigate();
  function logout() {
    localStorage.removeItem('access_token');
    navigate('/login');
  }
  return (
    <aside className="w-52 shrink-0 border-r border-gray-200 bg-white min-h-screen p-4 flex flex-col">
      <div className="mb-6">
        <h1 className="text-base font-bold text-gray-900">Admin</h1>
        <p className="text-xs text-gray-400">Analytics Dashboard</p>
      </div>
      <nav className="flex flex-col gap-1 flex-1">
        <NavLink to="/" end className={navClass}>Overview</NavLink>
        <NavLink to="/engagement" className={navClass}>Engagement</NavLink>
        <NavLink to="/growth" className={navClass}>Growth</NavLink>
        <NavLink to="/retention" className={navClass}>Retention</NavLink>
        <NavLink to="/content" className={navClass}>Content</NavLink>
        <NavLink to="/centrality" className={navClass}>Centrality</NavLink>
      </nav>
      <button
        onClick={logout}
        className="mt-4 text-xs text-gray-400 hover:text-gray-600 text-left px-4 py-2"
      >
        Sign out
      </button>
    </aside>
  );
}

function RequireAuth({ children }: { children: React.ReactNode }) {
  const token = localStorage.getItem('access_token');
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function Dashboard() {
  return (
    <div className="flex min-h-screen bg-gray-50">
      <Sidebar />
      <main className="flex-1 p-8 overflow-auto">
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/engagement" element={<EngagementPage />} />
          <Route path="/growth" element={<GrowthPage />} />
          <Route path="/retention" element={<RetentionPage />} />
          <Route path="/content" element={<ContentPage />} />
          <Route path="/centrality" element={<CentralityPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/*" element={<RequireAuth><Dashboard /></RequireAuth>} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
