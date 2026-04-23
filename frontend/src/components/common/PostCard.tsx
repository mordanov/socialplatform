import { useState } from 'react';
import { Link } from 'react-router-dom';
import { likesApi, postsApi } from '../../utils/api';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { formatDistanceToNow } from 'date-fns';

interface Post {
  id: string;
  author_id: string;
  post_type: string;
  body: string | null;
  media_urls: string[] | null;
  tags: string[] | null;
  visibility: string;
  created_at: string;
}

const REACTIONS = ['👍', '❤️', '😂', '😮', '😢', '😡'];

export default function PostCard({ post }: { post: Post }) {
  const qc = useQueryClient();
  const [showReactions, setShowReactions] = useState(false);

  const { data: likeData } = useQuery({
    queryKey: ['like-status', post.id],
    queryFn: () => likesApi.didILike(post.id).then((r) => r.data),
  });

  const { data: countData } = useQuery({
    queryKey: ['like-count', post.id],
    queryFn: () => likesApi.count(post.id).then((r) => r.data),
  });

  const likeMutation = useMutation({
    mutationFn: () =>
      likeData?.liked ? likesApi.unlike(post.id) : likesApi.like(post.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['like-status', post.id] });
      qc.invalidateQueries({ queryKey: ['like-count', post.id] });
    },
  });

  const reactMutation = useMutation({
    mutationFn: (emoji: string) => postsApi.react(post.id, emoji),
    onSuccess: () => setShowReactions(false),
  });

  return (
    <article className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
      {/* Header */}
      <div className="flex items-center gap-3 mb-3">
        <div className="w-9 h-9 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 font-semibold text-sm">
          {post.author_id.slice(0, 2).toUpperCase()}
        </div>
        <div>
          <Link
            to={`/profile/${post.author_id}`}
            className="text-sm font-medium text-gray-900 hover:underline"
          >
            {post.author_id.slice(0, 8)}…
          </Link>
          <p className="text-xs text-gray-400">
            {formatDistanceToNow(new Date(post.created_at), { addSuffix: true })}
            {' · '}
            <span className="capitalize">{post.post_type}</span>
          </p>
        </div>
      </div>

      {/* Body */}
      {post.body && (
        <p className="text-gray-800 text-sm leading-relaxed whitespace-pre-wrap mb-3">
          {post.body}
        </p>
      )}

      {/* Media */}
      {post.media_urls && post.media_urls.length > 0 && (
        <div className="grid grid-cols-2 gap-2 mb-3 rounded-lg overflow-hidden">
          {post.media_urls.slice(0, 4).map((url, i) => (
            <img
              key={i}
              src={url}
              alt=""
              className="w-full h-40 object-cover"
            />
          ))}
        </div>
      )}

      {/* Tags */}
      {post.tags && post.tags.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-3">
          {post.tags.map((tag) => (
            <span key={tag} className="text-xs text-blue-600 hover:underline cursor-pointer">
              #{tag}
            </span>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-4 pt-3 border-t border-gray-100">
        <button
          onClick={() => likeMutation.mutate()}
          className={`flex items-center gap-1.5 text-sm transition-colors ${
            likeData?.liked ? 'text-blue-600 font-medium' : 'text-gray-500 hover:text-blue-600'
          }`}
        >
          <span>{likeData?.liked ? '👍' : '👍'}</span>
          <span>{countData?.count ?? 0}</span>
        </button>

        <Link
          to={`/post/${post.id}`}
          className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
        >
          💬 Comment
        </Link>

        <div className="relative">
          <button
            onClick={() => setShowReactions((v) => !v)}
            className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
          >
            😊 React
          </button>
          {showReactions && (
            <div className="absolute bottom-full left-0 mb-1 bg-white border border-gray-200 rounded-full px-2 py-1 flex gap-1 shadow-lg z-10">
              {REACTIONS.map((emoji) => (
                <button
                  key={emoji}
                  onClick={() => reactMutation.mutate(emoji)}
                  className="text-lg hover:scale-125 transition-transform"
                >
                  {emoji}
                </button>
              ))}
            </div>
          )}
        </div>

        <Link
          to={`/post/${post.id}`}
          className="ml-auto text-xs text-gray-400 hover:text-gray-600"
        >
          View →
        </Link>
      </div>
    </article>
  );
}
