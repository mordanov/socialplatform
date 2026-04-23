// PostDetailPage.tsx — full post + threaded comments
import { useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { postsApi, commentsApi } from '../utils/api';
import PostCard from '../components/common/PostCard';

export default function PostDetailPage() {
  const { postId } = useParams<{ postId: string }>();
  const qc = useQueryClient();
  const [comment, setComment] = useState('');

  const { data: post } = useQuery({
    queryKey: ['post', postId],
    queryFn: () => postsApi.get(postId!).then((r) => r.data),
  });

  const { data: comments } = useQuery({
    queryKey: ['comments', postId],
    queryFn: () => commentsApi.list(postId!).then((r) => r.data),
  });

  const addComment = useMutation({
    mutationFn: () => commentsApi.create(postId!, comment),
    onSuccess: () => {
      setComment('');
      qc.invalidateQueries({ queryKey: ['comments', postId] });
    },
  });

  if (!post) return <div className="text-center py-12 text-gray-400">Loading…</div>;

  return (
    <div className="max-w-2xl mx-auto flex flex-col gap-4">
      <PostCard post={post} />

      <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">
          Comments ({comments?.length ?? 0})
        </h2>

        <div className="flex gap-2 mb-4">
          <input
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && addComment.mutate()}
            placeholder="Write a comment…"
            className="flex-1 border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onClick={() => addComment.mutate()}
            disabled={!comment.trim() || addComment.isPending}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            Post
          </button>
        </div>

        <div className="flex flex-col gap-3">
          {comments?.map((c: { id: string; author_id: string; body: string; created_at: string }) => (
            <div key={c.id} className="flex gap-3">
              <div className="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center text-xs font-medium text-gray-600">
                {c.author_id.slice(0, 2).toUpperCase()}
              </div>
              <div className="flex-1 bg-gray-50 rounded-lg px-3 py-2">
                <p className="text-xs font-medium text-gray-700 mb-0.5">{c.author_id.slice(0, 8)}…</p>
                <p className="text-sm text-gray-800">{c.body}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
