import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import { analyticsApi } from '../utils/api';

const COLORS = ['#2563eb', '#7c3aed', '#0891b2', '#059669', '#d97706'];

export default function ContentPage() {
  const [days, setDays] = useState(7);
  const { data, isLoading } = useQuery({
    queryKey: ['content', days],
    queryFn: () => analyticsApi.content(days).then((r) => r.data),
  });

  const topPosts = data?.top_posts ?? [];

  // Aggregate post type breakdown from top posts (for pie chart)
  const typeBreakdown = topPosts.reduce((acc: Record<string, number>, p: { post_id: string; total_engagement: number }) => {
    // In a real scenario this would come from a dedicated endpoint
    acc['text'] = (acc['text'] ?? 0) + 1;
    return acc;
  }, {});
  const pieData = Object.entries(typeBreakdown).map(([name, value]) => ({ name, value }));

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Content Performance</h1>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none"
        >
          <option value={7}>Last 7 days</option>
          <option value={14}>Last 14 days</option>
          <option value={30}>Last 30 days</option>
        </select>
      </div>

      {isLoading ? (
        <div className="bg-white rounded-xl border border-gray-200 h-72 animate-pulse mb-5" />
      ) : (
        <>
          <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm mb-5">
            <p className="text-sm font-semibold text-gray-700 mb-4">Top posts by total engagement</p>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={topPosts.slice(0, 10)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="post_id"
                  tick={{ fontSize: 10 }}
                  width={90}
                  tickFormatter={(v: string) => v.slice(0, 8) + '…'}
                />
                <Tooltip />
                <Legend />
                <Bar dataKey="likes" stackId="a" fill="#93c5fd" name="Likes" />
                <Bar dataKey="comments" stackId="a" fill="#2563eb" name="Comments" />
                <Bar dataKey="reactions" stackId="a" fill="#1d4ed8" name="Reactions" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
            <p className="text-sm font-semibold text-gray-700 mb-2">Top 10 posts table</p>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-100 text-xs text-gray-500">
                    <th className="text-left py-2 pr-4">Post ID</th>
                    <th className="text-right py-2 pr-4">Likes</th>
                    <th className="text-right py-2 pr-4">Comments</th>
                    <th className="text-right py-2 pr-4">Reactions</th>
                    <th className="text-right py-2">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {topPosts.map((p: { post_id: string; likes: number; comments: number; reactions: number; total_engagement: number }) => (
                    <tr key={p.post_id} className="border-b border-gray-50 hover:bg-gray-50">
                      <td className="py-2 pr-4 font-mono text-xs text-gray-600">{p.post_id.slice(0, 12)}…</td>
                      <td className="py-2 pr-4 text-right">{p.likes}</td>
                      <td className="py-2 pr-4 text-right">{p.comments}</td>
                      <td className="py-2 pr-4 text-right">{p.reactions}</td>
                      <td className="py-2 text-right font-semibold text-blue-700">{p.total_engagement}</td>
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
