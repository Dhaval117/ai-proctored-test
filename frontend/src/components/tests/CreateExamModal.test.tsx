import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { CreateExamModal } from '../CreateExamModal'
import { api } from '../../lib/api'
import { ThemeProvider } from '../../context/ThemeContext'

vi.mock('../../lib/api', () => ({
  api: {
    createAdminSession: vi.fn(),
    parseResume: vi.fn(),
  },
}))

describe('CreateExamModal', () => {
  it('renders correctly and opens modal', () => {
    render(
      <ThemeProvider>
        <CreateExamModal onSuccess={vi.fn()} />
      </ThemeProvider>
    )
    const btn = screen.getByText('Create Exam')
    expect(btn).toBeInTheDocument()
    
    // Open modal
    fireEvent.click(btn)
    expect(screen.getByText('Create New Exam')).toBeInTheDocument()
    expect(screen.getByRole('tablist')).toHaveStyle({
      gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
    })
  })

  it('submits form and calls createAdminSession', async () => {
    const mockOnSuccess = vi.fn()
    vi.mocked(api.createAdminSession).mockResolvedValue({
      session_id: '123',
      candidate_id: '456',
      status: 'SETUP' as any,
      message: 'Created',
    })

    render(
      <ThemeProvider>
        <CreateExamModal onSuccess={mockOnSuccess} />
      </ThemeProvider>
    )
    
    // Open modal
    fireEvent.click(screen.getByText('Create Exam'))
    
    // Fill form
    fireEvent.change(screen.getByLabelText(/Candidate Name/i), { target: { value: 'John Doe' } })
    fireEvent.change(screen.getByLabelText(/Candidate Email/i), { target: { value: 'john@example.com' } })
    fireEvent.change(screen.getByLabelText(/Technology \/ Language/i), { target: { value: 'TypeScript' } })
    fireEvent.change(screen.getByLabelText(/Exam Tier/i), { target: { value: 'ADVANCED' } })
    
    // Submit
    const submitBtn = screen.getAllByText('Create Exam')[1] // The second one is the submit button
    fireEvent.click(submitBtn)
    
    await waitFor(() => {
      expect(api.createAdminSession).toHaveBeenCalledWith({
        name: 'John Doe',
        email: 'john@example.com',
        expires_in_hours: 24,
        num_questions: 5,
        follow_ups_per_question: 1,
        language: 'TypeScript',
        exam_tier: 'ADVANCED',
      })
      expect(mockOnSuccess).toHaveBeenCalled()
    })
  })

  it('submits the selected tier and parsed resume text for resume-based exams', async () => {
      vi.mocked(api.parseResume).mockResolvedValue({
        language: 'Resume Based',
        projects_summary: 'Parsed resume content',
      })
      vi.mocked(api.createAdminSession).mockResolvedValue({
        session_id: '123',
        candidate_id: '456',
        status: 'SETUP' as any,
        message: 'Created',
      })

      render(
        <ThemeProvider>
          <CreateExamModal onSuccess={vi.fn()} />
        </ThemeProvider>
      )

      fireEvent.click(screen.getByText('Create Exam'))
      fireEvent.click(screen.getAllByText('Resume Upload')[0])
      fireEvent.change(screen.getByLabelText(/Candidate Name/i), { target: { value: 'Jane Doe' } })
      fireEvent.change(screen.getByLabelText(/Candidate Email/i), { target: { value: 'jane@example.com' } })
      const resumeInput = screen.getByLabelText(/Upload PDF Resume/i) as HTMLInputElement
      expect(resumeInput).not.toBeNull()
      fireEvent.change(resumeInput!, {
        target: { files: [new File(['resume'], 'resume.pdf', { type: 'application/pdf' })] },
      })

      await waitFor(() => {
        expect(api.parseResume).toHaveBeenCalled()
      })
      fireEvent.change(screen.getByLabelText(/Exam Tier/i), { target: { value: 'BEGINNER' } })
      fireEvent.click(screen.getAllByText('Create Exam')[1])

      await waitFor(() => {
        expect(api.createAdminSession).toHaveBeenCalledWith({
          name: 'Jane Doe',
          email: 'jane@example.com',
          expires_in_hours: 24,
          num_questions: 5,
          follow_ups_per_question: 1,
          language: 'Resume Based',
          exam_tier: 'BEGINNER',
          resume_text: 'Parsed resume content',
      })
    })
  })
})
