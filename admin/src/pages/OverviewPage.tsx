// OverviewPage.tsx
import { useQuery } from '@tanstack/react-query';
import { analyticsApi } from '../utils/api';

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
      <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-1">{label}</p>
      <p className="text-3xl font-bold text-gray-900">{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
    </div>
  );
}

export default function OverviewPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['analytics-overview'],
    queryFn: () => analyticsApi.overview().then((r) => r.data),
    refetchInterval: 30_000,
  });

  const counters = data?.realtime_counters ?? {};
  const today = data?.today ?? {};

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Overview</h1>
      {isLoading ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="bg-white rounded-xl border border-gray-200 p-5 animate-pulse h-24" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard label="Today's posts" value={today.posts ?? 0} sub="Total new posts today" />
            <StatCard label="Today's likes" value={counters['post.liked'] ?? 0} sub="Real-time" />
            <StatCard label="New comments" value={counters['comment.created'] ?? 0} sub="Real-time" />
            <StatCard label="New follows" value={today.new_follows ?? 0} sub="Today" />
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard label="DAU" value={today.dau ?? 0} sub="Daily active users" />
            <StatCard label="New users" value={today.new_users ?? 0} sub="Registered today" />
            <StatCard label="Posts created" value={counters['post.created'] ?? 0} sub="Real-time counter" />
            <StatCard label="Deletions" value={counters['account.deleted'] ?? 0} sub="GDPR erasures" />
          </div>
        </>
      )}
    </div>
  );
}
