// EngagementPage.tsx
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar,
} from 'recharts';
import { analyticsApi } from '../utils/api';

export function EngagementPage() {
  const [days, setDays] = useState(30);
  const { data, isLoading } = useQuery({
    queryKey: ['engagement', days],
    queryFn: () => analyticsApi.engagement(days).then((r) => r.data),
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Engagement Rate</h1>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none"
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>

      {isLoading ? (
        <div className="bg-white rounded-xl border border-gray-200 h-72 animate-pulse" />
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm mb-6">
          <p className="text-sm font-medium text-gray-600 mb-4">Engagement rate = (likes + comments) / posts</p>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={data?.data ?? []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: number) => [v.toFixed(2), '']} />
              <Legend />
              <Line type="monotone" dataKey="engagement_rate" stroke="#2563eb" strokeWidth={2} dot={false} name="Engagement rate" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {!isLoading && data?.data && (
        <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
          <p className="text-sm font-medium text-gray-600 mb-4">Posts vs likes vs comments</p>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="posts" fill="#93c5fd" name="Posts" />
              <Bar dataKey="likes" fill="#2563eb" name="Likes" />
              <Bar dataKey="comments" fill="#1d4ed8" name="Comments" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

export default EngagementPage;
