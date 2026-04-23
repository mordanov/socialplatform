import { useState, FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { postsApi } from '../utils/api';

type PostType = 'text' | 'photo' | 'video' | 'event' | 'poll';
type Visibility = 'public' | 'followers' | 'only_me';

const POST_TYPES: { value: PostType; label: string; icon: string }[] = [
  { value: 'text', label: 'Text', icon: '📝' },
  { value: 'photo', label: 'Photo', icon: '📷' },
  { value: 'video', label: 'Video', icon: '🎬' },
  { value: 'event', label: 'Event', icon: '📅' },
  { value: 'poll', label: 'Poll', icon: '📊' },
];

export default function CreatePostPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [postType, setPostType] = useState<PostType>('text');
  const [body, setBody] = useState('');
  const [tags, setTags] = useState('');
  const [visibility, setVisibility] = useState<Visibility>('public');
  const [mediaFiles, setMediaFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');

  const createMutation = useMutation({
    mutationFn: (data: object) => postsApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['feed'] });
      navigate('/');
    },
    onError: () => setError('Failed to create post. Please try again.'),
  });

  const uploadMedia = async (files: File[]): Promise<string[]> => {
    const urls: string[] = [];
    for (const file of files) {
      const { data } = await postsApi.presignMedia(file.type, file.name);
      await fetch(data.upload_url, {
        method: 'PUT',
        body: file,
        headers: { 'Content-Type': file.type },
      });
      urls.push(data.cdn_url);
    }
    return urls;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');

    if (!body.trim() && mediaFiles.length === 0) {
      setError('Post must have content or media');
      return;
    }

    let mediaUrls: string[] = [];
    if (mediaFiles.length > 0) {
      setUploading(true);
      try {
        mediaUrls = await uploadMedia(mediaFiles);
      } catch {
        setError('Media upload failed');
        setUploading(false);
        return;
      }
      setUploading(false);
    }

    createMutation.mutate({
      post_type: postType,
      body: body.trim() || null,
      media_urls: mediaUrls.length > 0 ? mediaUrls : null,
      tags: tags.split(',').map((t) => t.trim()).filter(Boolean),
      visibility,
    });
  };

  const isSubmitting = uploading || createMutation.isPending;

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-xl font-bold text-gray-900 mb-5">Create Post</h1>

      <div className="bg-white rounded-xl border border-gray-200 p-6 shadow-sm">
        {/* Post type selector */}
        <div className="flex gap-2 mb-5">
          {POST_TYPES.map(({ value, label, icon }) => (
            <button
              key={value}
              type="button"
              onClick={() => setPostType(value)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium border transition-colors ${
                postType === value
                  ? 'bg-blue-600 text-white border-blue-600'
                  : 'border-gray-200 text-gray-600 hover:border-gray-300'
              }`}
            >
              {icon} {label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          {error && (
            <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-lg px-4 py-3">
              {error}
            </div>
          )}

          <textarea
            placeholder="What's on your mind?"
            value={body}
            onChange={(e) => setBody(e.target.value)}
            rows={5}
            maxLength={5000}
            className="w-full border border-gray-200 rounded-lg px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
          />

          {(postType === 'photo' || postType === 'video') && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                {postType === 'photo' ? 'Photos (up to 10)' : 'Video'}
              </label>
              <input
                type="file"
                accept={postType === 'photo' ? 'image/*' : 'video/*'}
                multiple={postType === 'photo'}
                onChange={(e) => setMediaFiles(Array.from(e.target.files ?? []))}
                className="w-full text-sm text-gray-600 file:mr-3 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-medium file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
              />
              {mediaFiles.length > 0 && (
                <p className="text-xs text-gray-500 mt-1">{mediaFiles.length} file(s) selected</p>
              )}
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Tags (comma-separated)
            </label>
            <input
              type="text"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="travel, food, tech"
              className="w-full border border-gray-200 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Visibility</label>
            <select
              value={visibility}
              onChange={(e) => setVisibility(e.target.value as Visibility)}
              className="w-full border border-gray-200 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="public">Public — anyone can see</option>
              <option value="followers">Followers only</option>
              <option value="only_me">Only me</option>
            </select>
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="flex-1 py-2.5 border border-gray-200 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex-1 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              {uploading ? 'Uploading…' : isSubmitting ? 'Posting…' : 'Post'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
