import { useState, useEffect, FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import { profileApi } from '../utils/api';

export default function EditProfilePage() {
  const navigate = useNavigate();
  const { data: profile } = useQuery({
    queryKey: ['my-profile'],
    queryFn: () => profileApi.me().then((r) => r.data),
  });

  const [form, setForm] = useState({
    display_name: '', bio: '', location: '', website: '', work: '', education: '',
  });

  useEffect(() => {
    if (profile) {
      setForm({
        display_name: profile.display_name ?? '',
        bio: profile.bio ?? '',
        location: profile.location ?? '',
        website: profile.website ?? '',
        work: profile.work ?? '',
        education: profile.education ?? '',
      });
    }
  }, [profile]);

  const mutation = useMutation({
    mutationFn: () => profileApi.update(form),
    onSuccess: () => navigate('/profile/me'),
  });

  const set = (field: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [field]: e.target.value }));

  return (
    <div className="max-w-xl mx-auto">
      <h1 className="text-xl font-bold text-gray-900 mb-5">Edit Profile</h1>
      <div className="bg-white rounded-xl border border-gray-200 p-6 shadow-sm">
        <div className="flex flex-col gap-4">
          {[
            { field: 'display_name', label: 'Display name', type: 'input' },
            { field: 'location', label: 'Location', type: 'input' },
            { field: 'website', label: 'Website URL', type: 'input' },
            { field: 'work', label: 'Work', type: 'input' },
            { field: 'education', label: 'Education', type: 'input' },
          ].map(({ field, label, type }) => (
            <div key={field}>
              <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
              <input
                type="text"
                value={(form as Record<string, string>)[field]}
                onChange={set(field)}
                className="w-full border border-gray-200 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          ))}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Bio</label>
            <textarea
              value={form.bio}
              onChange={set('bio')}
              rows={3}
              maxLength={500}
              className="w-full border border-gray-200 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
            />
          </div>
          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="flex-1 py-2.5 border border-gray-200 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              onClick={() => mutation.mutate()}
              disabled={mutation.isPending}
              className="flex-1 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              {mutation.isPending ? 'Saving…' : 'Save'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
