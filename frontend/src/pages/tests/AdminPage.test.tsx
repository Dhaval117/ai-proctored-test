import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { BrowserRouter } from 'react-router-dom'
import AdminPage from "../AdminPage"
import { api } from "../../lib/api"
import { ThemeProvider } from "../../context/ThemeContext"

vi.mock('../../lib/api', () => ({
  api: {
    getAdminSessions: vi.fn(),
  },
}))

describe('AdminPage (Story 5.1)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders admin dashboard header and filter controls', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    })

    vi.mocked(api.getAdminSessions).mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 10,
      sessions: [
        {
          session_id: '123e4567-e89b-12d3-a456-426614174000',
          candidate_name: 'Alice Smith',
          candidate_email: 'alice@example.com',
          language: 'Resume Based',
          exam_tier: 'ADVANCED',
          status: 'COMPLETED' as any,
          violation_count: 1,
          risk_score: 10,
          created_at: '2026-07-09T10:00:00Z',
        },
      ],
    })

    render(
      <ThemeProvider>
        <BrowserRouter>
          <AdminPage />
        </BrowserRouter>
      </ThemeProvider>
    )

    expect(screen.getByText(/Admin Portal - Exam Sessions/i)).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Alice Smith')).toBeInTheDocument()
      expect(screen.getByText('alice@example.com')).toBeInTheDocument()
      expect(screen.getByText('Resume Based')).toBeInTheDocument()
      expect(screen.getByText('Advanced')).toBeInTheDocument()
      expect(screen.getByRole('columnheader', { name: 'Language / Tier' })).toBeInTheDocument()
      expect(screen.getByRole('columnheader', { name: 'Exam Link' })).toBeInTheDocument()
      expect(screen.getByRole('link', { name: /\/exam\/123e4567-e89b-12d3-a456-426614174000$/ })).toHaveAttribute(
        'href',
        `${window.location.origin}/exam/123e4567-e89b-12d3-a456-426614174000`
      )
    })

    fireEvent.click(screen.getByRole('button', { name: 'Copy exam link for Alice Smith' }))
    expect(writeText).toHaveBeenCalledWith(
      `${window.location.origin}/exam/123e4567-e89b-12d3-a456-426614174000`
    )
  })
})
