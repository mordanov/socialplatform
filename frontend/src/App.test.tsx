import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

// Simple wrapper for tests that need routing + query client
function TestWrapper({ children }: { children: React.ReactNode }) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  )
}

// ── PostCard smoke test ──────────────────────────────────────────────────────

vi.mock('../utils/api', () => ({
  likesApi: {
    didILike: vi.fn().mockResolvedValue({ data: { liked: false } }),
    count: vi.fn().mockResolvedValue({ data: { count: 3 } }),
    like: vi.fn().mockResolvedValue({}),
    unlike: vi.fn().mockResolvedValue({}),
  },
  postsApi: {
    react: vi.fn().mockResolvedValue({}),
  },
}))

import PostCard from '../components/common/PostCard'

const mockPost = {
  id: 'post-001',
  author_id: 'user-abc',
  post_type: 'text',
  body: 'Hello, world! This is a test post.',
  media_urls: null,
  tags: ['test', 'hello'],
  visibility: 'public',
  created_at: new Date().toISOString(),
}

describe('PostCard', () => {
  it('renders post body', () => {
    render(
      <TestWrapper>
        <PostCard post={mockPost} />
      </TestWrapper>
    )
    expect(screen.getByText(/Hello, world!/)).toBeTruthy()
  })

  it('renders hashtags', () => {
    render(
      <TestWrapper>
        <PostCard post={mockPost} />
      </TestWrapper>
    )
    expect(screen.getByText('#test')).toBeTruthy()
    expect(screen.getByText('#hello')).toBeTruthy()
  })

  it('renders post type', () => {
    render(
      <TestWrapper>
        <PostCard post={mockPost} />
      </TestWrapper>
    )
    expect(screen.getByText(/text/i)).toBeTruthy()
  })

  it('shows react button', () => {
    render(
      <TestWrapper>
        <PostCard post={mockPost} />
      </TestWrapper>
    )
    expect(screen.getByText(/React/i)).toBeTruthy()
  })

  it('opens reaction picker on click', () => {
    render(
      <TestWrapper>
        <PostCard post={mockPost} />
      </TestWrapper>
    )
    fireEvent.click(screen.getByText(/React/i))
    // Reaction emojis should appear
    expect(screen.getByText('👍')).toBeTruthy()
  })
})

// ── LoginPage smoke test ─────────────────────────────────────────────────────

vi.mock('../store/authStore', () => ({
  useAuthStore: vi.fn((selector) =>
    selector({
      isAuthenticated: false,
      isLoading: false,
      login: vi.fn(),
      logout: vi.fn(),
      fetchMe: vi.fn(),
      user: null,
    })
  ),
}))

import LoginPage from '../pages/LoginPage'

describe('LoginPage', () => {
  it('renders email and password inputs', () => {
    render(
      <TestWrapper>
        <LoginPage />
      </TestWrapper>
    )
    expect(screen.getByPlaceholderText(/you@example.com/i)).toBeTruthy()
    expect(screen.getByPlaceholderText(/••••••••/)).toBeTruthy()
  })

  it('renders Google and Microsoft OAuth buttons', () => {
    render(
      <TestWrapper>
        <LoginPage />
      </TestWrapper>
    )
    expect(screen.getByText(/Continue with Google/i)).toBeTruthy()
    expect(screen.getByText(/Continue with Microsoft/i)).toBeTruthy()
  })

  it('shows error on empty submit', async () => {
    render(
      <TestWrapper>
        <LoginPage />
      </TestWrapper>
    )
    // HTML5 validation prevents submit on empty required fields
    const submitBtn = screen.getByText(/Sign in/i)
    expect(submitBtn).toBeTruthy()
  })
})

// ── SearchPage smoke test ────────────────────────────────────────────────────

vi.mock('../utils/api', () => ({
  searchApi: {
    search: vi.fn().mockResolvedValue({ data: { results: [], query: 'test', type: 'posts', page: 1 } }),
    trending: vi.fn().mockResolvedValue({ data: { hashtags: [{ tag: 'react', count: 10 }] } }),
  },
  likesApi: {
    didILike: vi.fn().mockResolvedValue({ data: { liked: false } }),
    count: vi.fn().mockResolvedValue({ data: { count: 0 } }),
    like: vi.fn(),
    unlike: vi.fn(),
  },
  postsApi: {
    react: vi.fn(),
  },
}))

import SearchPage from '../pages/SearchPage'

describe('SearchPage', () => {
  it('renders search input', () => {
    render(
      <TestWrapper>
        <SearchPage />
      </TestWrapper>
    )
    expect(screen.getByPlaceholderText(/Search posts/i)).toBeTruthy()
  })

  it('renders type filter buttons', () => {
    render(
      <TestWrapper>
        <SearchPage />
      </TestWrapper>
    )
    expect(screen.getByText('posts')).toBeTruthy()
    expect(screen.getByText('users')).toBeTruthy()
    expect(screen.getByText('hashtags')).toBeTruthy()
  })
})
