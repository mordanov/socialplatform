// ProfilePage.tsx
import { useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { profileApi } from '../utils/api';
import { useAuthStore } from '../store/authStore';

export default function ProfilePage() {
  const { userId } = useParams<{ userId: string }>();
  const currentUser = useAuthStore((s) => s.user);
  const qc = useQueryClient();

  const { data: profile, isLoading } = useQuery({
    queryKey: ['profile', userId],
    queryFn: () => profileApi.get(userId!).then((r) => r.data),
  });

  const followMutation = useMutation({
    mutationFn: () => profileApi.follow(userId!),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['profile', userId] }),
  });

  if (isLoading) return <div className="text-center py-12 text-gray-400">Loading…</div>;
  if (!profile) return <div className="text-center py-12 text-gray-400">Profile not found</div>;

  const isOwnProfile = currentUser?.id === userId;

  return (
    <div className="max-w-2xl mx-auto">
      <div className="bg-white rounded-xl border border-gray-200 p-6 shadow-sm">
        <div className="flex items-start justify-between mb-4">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 text-2xl font-bold">
              {profile.display_name?.slice(0, 1) ?? '?'}
            </div>
            <div>
              <h1 className="text-xl font-bold text-gray-900">{profile.display_name ?? 'Anonymous'}</h1>
              {profile.location && <p className="text-sm text-gray-500">📍 {profile.location}</p>}
            </div>
          </div>
          {!isOwnProfile && (
            <button
              onClick={() => followMutation.mutate()}
              disabled={followMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              Follow
            </button>
          )}
        </div>
        {profile.bio && <p className="text-gray-700 text-sm mb-3">{profile.bio}</p>}
        <div className="flex gap-4 text-sm text-gray-500">
          {profile.work && <span>💼 {profile.work}</span>}
          {profile.education && <span>🎓 {profile.education}</span>}
          {profile.website && (
            <a href={profile.website} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline">
              🔗 Website
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
