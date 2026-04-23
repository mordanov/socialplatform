// NotificationsPage.tsx
import { useQuery, useMutation } from '@tanstack/react-query';
import { notificationsApi } from '../utils/api';
import { formatDistanceToNow } from 'date-fns';

const ICON: Record<string, string> = {
  'post.liked': '👍',
  'user.followed': '👤',
  'comment.created': '💬',
  'post.reacted': '😊',
};

export default function NotificationsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => notificationsApi.list().then((r) => r.data),
  });

  const readAll = useMutation({ mutationFn: () => notificationsApi.readAll() });

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-xl font-bold text-gray-900">Notifications</h1>
        <button
          onClick={() => readAll.mutate()}
          className="text-sm text-blue-600 hover:underline"
        >
          Mark all read
        </button>
      </div>

      {isLoading && <div className="text-center py-8 text-gray-400 text-sm">Loading…</div>}

      {data?.length === 0 && (
        <div className="text-center py-12 text-gray-400">No notifications yet</div>
      )}

      <div className="flex flex-col gap-2">
        {data?.map((n: { id: string; event_type: string; data: Record<string, string>; is_read: boolean; created_at: string }) => (
          <div
            key={n.id}
            className={`bg-white rounded-xl border p-4 flex items-start gap-3 ${
              n.is_read ? 'border-gray-100' : 'border-blue-200 bg-blue-50'
            }`}
          >
            <span className="text-xl">{ICON[n.event_type] ?? '🔔'}</span>
            <div className="flex-1 min-w-0">
              <p className="text-sm text-gray-800">
                <span className="font-medium">{n.data.liker_id ?? n.data.follower_id ?? 'Someone'}</span>
                {' '}
                {n.event_type === 'post.liked' && 'liked your post'}
                {n.event_type === 'user.followed' && 'followed you'}
                {n.event_type === 'comment.created' && 'commented on your post'}
                {n.event_type === 'post.reacted' && `reacted ${n.data.emoji} to your post`}
              </p>
              <p className="text-xs text-gray-400 mt-0.5">
                {formatDistanceToNow(new Date(n.created_at), { addSuffix: true })}
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
