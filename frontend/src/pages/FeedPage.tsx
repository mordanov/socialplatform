import { useState } from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { feedApi, postsApi } from '../utils/api';
import PostCard from '../components/common/PostCard';

export default function FeedPage() {
  const [algorithm, setAlgorithm] = useState<'chronological' | 'algorithmic'>('chronological');

  const { data, fetchNextPage, hasNextPage, isFetchingNextPage, isLoading, isError } =
    useInfiniteQuery({
      queryKey: ['feed', algorithm],
      queryFn: ({ pageParam }) => feedApi.getFeed(pageParam as string | undefined).then((r) => r.data),
      getNextPageParam: (last) => last.next_cursor ?? undefined,
      initialPageParam: undefined,
    });

  const postIds = data?.pages.flatMap((p) => p.feed.map((item: { post_id: string }) => item.post_id)) ?? [];

  if (isLoading) {
    return (
      <div className="flex flex-col gap-4">
        {[...Array(3)].map((_, i) => (
          <div key={i} className="bg-white rounded-xl border border-gray-200 p-5 animate-pulse">
            <div className="flex gap-3 mb-3">
              <div className="w-9 h-9 rounded-full bg-gray-200" />
              <div className="flex flex-col gap-2">
                <div className="h-3 w-24 bg-gray-200 rounded" />
                <div className="h-2 w-16 bg-gray-100 rounded" />
              </div>
            </div>
            <div className="h-4 bg-gray-100 rounded mb-2" />
            <div className="h-4 bg-gray-100 rounded w-3/4" />
          </div>
        ))}
      </div>
    );
  }

  if (isError) {
    return (
      <div className="text-center py-12 text-gray-500">
        Failed to load feed. Please try again.
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto">
      {/* Feed toggle */}
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-xl font-bold text-gray-900">Your Feed</h1>
        <div className="flex rounded-lg border border-gray-200 overflow-hidden text-sm">
          {(['chronological', 'algorithmic'] as const).map((mode) => (
            <button
              key={mode}
              onClick={() => setAlgorithm(mode)}
              className={`px-3 py-1.5 font-medium transition-colors capitalize ${
                algorithm === mode
                  ? 'bg-blue-600 text-white'
                  : 'text-gray-600 hover:bg-gray-50'
              }`}
            >
              {mode}
            </button>
          ))}
        </div>
      </div>

      {postIds.length === 0 ? (
        <div className="text-center py-16 text-gray-400">
          <p className="text-lg mb-2">Your feed is empty</p>
          <p className="text-sm">Follow people or create a post to get started</p>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          {/* We'd normally fetch post details here — this renders post IDs from the feed index */}
          {data?.pages.flatMap((page) =>
            page.feed.map((item: { post_id: string; post_type: string; author_id: string; created_at: string }) => (
              <PostCard
                key={item.post_id}
                post={{
                  id: item.post_id,
                  author_id: item.author_id,
                  post_type: item.post_type,
                  body: null,
                  media_urls: null,
                  tags: null,
                  visibility: 'public',
                  created_at: item.created_at,
                }}
              />
            ))
          )}
        </div>
      )}

      {hasNextPage && (
        <div className="mt-6 text-center">
          <button
            onClick={() => fetchNextPage()}
            disabled={isFetchingNextPage}
            className="px-6 py-2.5 bg-white border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 transition-colors"
          >
            {isFetchingNextPage ? 'Loading…' : 'Load more'}
          </button>
        </div>
      )}
    </div>
  );
}
