import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { searchApi } from '../utils/api';
import { Link } from 'react-router-dom';

type SearchType = 'posts' | 'users' | 'hashtags';

export default function SearchPage() {
  const [query, setQuery] = useState('');
  const [type, setType] = useState<SearchType>('posts');
  const [submitted, setSubmitted] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['search', submitted, type],
    queryFn: () => searchApi.search(submitted, type).then((r) => r.data),
    enabled: submitted.length > 0,
  });

  const { data: trending } = useQuery({
    queryKey: ['trending'],
    queryFn: () => searchApi.trending().then((r) => r.data),
  });

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-xl font-bold text-gray-900 mb-5">Search</h1>

      <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm mb-5">
        <div className="flex gap-3 mb-4">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && setSubmitted(query)}
            placeholder="Search posts, people, hashtags…"
            className="flex-1 border border-gray-200 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onClick={() => setSubmitted(query)}
            disabled={!query.trim()}
            className="px-5 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            Search
          </button>
        </div>

        <div className="flex gap-2">
          {(['posts', 'users', 'hashtags'] as SearchType[]).map((t) => (
            <button
              key={t}
              onClick={() => setType(t)}
              className={`px-3 py-1.5 rounded-full text-sm font-medium border transition-colors capitalize ${
                type === t
                  ? 'bg-blue-600 text-white border-blue-600'
                  : 'border-gray-200 text-gray-600 hover:border-gray-300'
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      {/* Trending */}
      {!submitted && trending?.hashtags?.length > 0 && (
        <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm mb-5">
          <h2 className="text-sm font-semibold text-gray-700 mb-3">Trending now</h2>
          <div className="flex flex-wrap gap-2">
            {trending.hashtags.map((h: { tag: string; count: number }) => (
              <button
                key={h.tag}
                onClick={() => { setQuery(h.tag); setSubmitted(h.tag); setType('posts'); }}
                className="text-sm text-blue-600 hover:underline"
              >
                #{h.tag} <span className="text-gray-400 text-xs">({h.count})</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Results */}
      {isLoading && (
        <div className="text-center py-8 text-gray-400 text-sm">Searching…</div>
      )}

      {data && data.results.length === 0 && (
        <div className="text-center py-8 text-gray-400 text-sm">No results found for "{submitted}"</div>
      )}

      {data?.results && data.results.length > 0 && (
        <div className="flex flex-col gap-3">
          {type === 'posts' && data.results.map((r: { id: string; body: string; author_id: string; created_at: string }) => (
            <Link
              key={r.id}
              to={`/post/${r.id}`}
              className="bg-white rounded-xl border border-gray-200 p-4 hover:border-blue-300 transition-colors"
            >
              <p className="text-sm text-gray-800 line-clamp-3">{r.body}</p>
              <p className="text-xs text-gray-400 mt-2">{r.author_id} · {r.created_at?.slice(0, 10)}</p>
            </Link>
          ))}

          {type === 'users' && data.results.map((r: { id: string; username: string }) => (
            <Link
              key={r.id}
              to={`/profile/${r.id}`}
              className="bg-white rounded-xl border border-gray-200 p-4 flex items-center gap-3 hover:border-blue-300 transition-colors"
            >
              <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 font-semibold">
                {r.username?.slice(0, 2).toUpperCase()}
              </div>
              <span className="text-sm font-medium text-gray-900">@{r.username}</span>
            </Link>
          ))}

          {type === 'hashtags' && data.results.map((r: { tag: string; count: number }) => (
            <button
              key={r.tag}
              onClick={() => { setQuery(r.tag); setSubmitted(r.tag); setType('posts'); }}
              className="bg-white rounded-xl border border-gray-200 p-4 text-left hover:border-blue-300 transition-colors"
            >
              <span className="text-blue-600 font-medium">#{r.tag}</span>
              <span className="text-xs text-gray-400 ml-2">{r.count} posts</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
