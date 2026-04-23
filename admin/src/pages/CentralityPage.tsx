import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { analyticsApi } from '../utils/api';

interface CentralityUser {
  user_id: string;
  degree_centrality: number;
  betweenness_approx: number;
}

export default function CentralityPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['centrality'],
    queryFn: () => analyticsApi.centrality().then((r) => r.data),
  });

  const users: CentralityUser[] = data?.top_users ?? [];
  const top20 = users.slice(0, 20).map((u) => ({
    ...u,
    label: u.user_id.slice(0, 8) + '…',
  }));

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Social Graph Centrality</h1>
      <p className="text-sm text-gray-500 mb-6">
        Degree centrality measures how many direct connections a user has. Betweenness approximates
        how often a user acts as a bridge between others. Updated weekly via NetworkX.
      </p>

      {isLoading ? (
        <div className="bg-white rounded-xl border border-gray-200 h-72 animate-pulse" />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mb-5">
            <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
              <p className="text-sm font-semibold text-gray-700 mb-4">Degree centrality — top 20</p>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={top20} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis type="number" tick={{ fontSize: 10 }} domain={[0, 1]} tickFormatter={(v) => v.toFixed(2)} />
                  <YAxis type="category" dataKey="label" tick={{ fontSize: 10 }} width={72} />
                  <Tooltip formatter={(v: number) => v.toFixed(4)} />
                  <Bar dataKey="degree_centrality" fill="#2563eb" name="Degree" />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
              <p className="text-sm font-semibold text-gray-700 mb-4">Betweenness — top 20</p>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={top20} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis type="number" tick={{ fontSize: 10 }} tickFormatter={(v) => v.toFixed(3)} />
                  <YAxis type="category" dataKey="label" tick={{ fontSize: 10 }} width={72} />
                  <Tooltip formatter={(v: number) => v.toFixed(5)} />
                  <Bar dataKey="betweenness_approx" fill="#7c3aed" name="Betweenness" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
            <p className="text-sm font-semibold text-gray-700 mb-3">Full ranked table</p>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-100 text-xs text-gray-500">
                    <th className="text-left py-2 pr-4">Rank</th>
                    <th className="text-left py-2 pr-4">User ID</th>
                    <th className="text-right py-2 pr-4">Degree centrality</th>
                    <th className="text-right py-2">Betweenness</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u, i) => (
                    <tr key={u.user_id} className="border-b border-gray-50 hover:bg-gray-50">
                      <td className="py-2 pr-4 text-gray-400 text-xs">#{i + 1}</td>
                      <td className="py-2 pr-4 font-mono text-xs text-gray-700">{u.user_id}</td>
                      <td className="py-2 pr-4 text-right font-medium text-blue-700">
                        {u.degree_centrality.toFixed(4)}
                      </td>
                      <td className="py-2 text-right text-purple-700">
                        {u.betweenness_approx.toFixed(5)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
