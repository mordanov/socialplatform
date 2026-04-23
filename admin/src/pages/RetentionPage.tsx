import { useQuery } from '@tanstack/react-query';
import { analyticsApi } from '../utils/api';

function RetentionBar({ value, label }: { value: number; label: string }) {
  const color = value >= 40 ? 'bg-green-500' : value >= 20 ? 'bg-yellow-500' : 'bg-red-400';
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs text-gray-500 w-6">{label}</span>
      <div className="flex-1 bg-gray-100 rounded-full h-3 overflow-hidden">
        <div className={`h-full rounded-full ${color} transition-all`} style={{ width: `${Math.min(value, 100)}%` }} />
      </div>
      <span className="text-xs font-medium text-gray-700 w-10 text-right">{value}%</span>
    </div>
  );
}

export default function RetentionPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['retention'],
    queryFn: () => analyticsApi.retention().then((r) => r.data),
  });

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Audience Retention</h1>
      <p className="text-sm text-gray-500 mb-5">
        Cohort retention — percentage of users who returned after D1, D7, and D30 of signup.
      </p>

      {isLoading ? (
        <div className="bg-white rounded-xl border border-gray-200 h-72 animate-pulse" />
      ) : (
        <div className="flex flex-col gap-4">
          {data?.cohorts?.map((cohort: {
            week: string;
            cohort_size: number;
            d1_retention: number;
            d7_retention: number;
            d30_retention: number;
          }) => (
            <div key={cohort.week} className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <p className="text-sm font-semibold text-gray-900">Week of {cohort.week}</p>
                  <p className="text-xs text-gray-400">{cohort.cohort_size} users</p>
                </div>
              </div>
              <div className="flex flex-col gap-2">
                <RetentionBar value={cohort.d1_retention} label="D1" />
                <RetentionBar value={cohort.d7_retention} label="D7" />
                <RetentionBar value={cohort.d30_retention} label="D30" />
              </div>
            </div>
          ))}
          {(!data?.cohorts || data.cohorts.length === 0) && (
            <div className="text-center py-12 text-gray-400">No cohort data yet</div>
          )}
        </div>
      )}
    </div>
  );
}
