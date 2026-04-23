import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { profileApi } from '../utils/api';

type Visibility = 'public' | 'followers' | 'only_me';

const OPTIONS: { value: Visibility; label: string; desc: string }[] = [
  { value: 'public', label: 'Public', desc: 'Anyone can see this' },
  { value: 'followers', label: 'Followers only', desc: 'Only people who follow you' },
  { value: 'only_me', label: 'Only me', desc: 'Completely private' },
];

function VisibilitySelect({
  label,
  value,
  onChange,
}: {
  label: string;
  value: Visibility;
  onChange: (v: Visibility) => void;
}) {
  return (
    <div className="flex items-center justify-between py-4 border-b border-gray-100 last:border-0">
      <div>
        <p className="text-sm font-medium text-gray-900">{label}</p>
        <p className="text-xs text-gray-400 mt-0.5">
          {OPTIONS.find((o) => o.value === value)?.desc}
        </p>
      </div>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value as Visibility)}
        className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        {OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </div>
  );
}

export default function PrivacySettingsPage() {
  const { data: profile } = useQuery({
    queryKey: ['my-profile'],
    queryFn: () => profileApi.me().then((r) => r.data),
  });

  const [settings, setSettings] = useState({
    privacy_posts: (profile?.privacy_posts ?? 'public') as Visibility,
    privacy_followers: (profile?.privacy_followers ?? 'public') as Visibility,
    privacy_profile: (profile?.privacy_profile ?? 'public') as Visibility,
  });

  const mutation = useMutation({
    mutationFn: () => profileApi.updatePrivacy(settings),
  });

  const [saved, setSaved] = useState(false);
  const handleSave = async () => {
    await mutation.mutateAsync();
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="max-w-xl mx-auto">
      <h1 className="text-xl font-bold text-gray-900 mb-5">Privacy Settings</h1>

      <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm mb-5">
        <h2 className="text-sm font-semibold text-gray-700 mb-2">Who can see…</h2>
        <VisibilitySelect
          label="My posts"
          value={settings.privacy_posts}
          onChange={(v) => setSettings((s) => ({ ...s, privacy_posts: v }))}
        />
        <VisibilitySelect
          label="My follower list"
          value={settings.privacy_followers}
          onChange={(v) => setSettings((s) => ({ ...s, privacy_followers: v }))}
        />
        <VisibilitySelect
          label="My profile"
          value={settings.privacy_profile}
          onChange={(v) => setSettings((s) => ({ ...s, privacy_profile: v }))}
        />
      </div>

      <button
        onClick={handleSave}
        disabled={mutation.isPending}
        className="w-full py-3 bg-blue-600 text-white rounded-xl text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
      >
        {saved ? '✓ Saved' : mutation.isPending ? 'Saving…' : 'Save Privacy Settings'}
      </button>
    </div>
  );
}
