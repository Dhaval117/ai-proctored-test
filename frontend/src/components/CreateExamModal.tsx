import React, { useState, useRef } from 'react';
import {
    Dialog,
    DialogTrigger,
    DialogSurface,
    DialogTitle,
    DialogBody,
    DialogActions,
    DialogContent,
    Button,
    Input,
    Label,
    Spinner,
    TabList,
    Tab
} from '@fluentui/react-components';
import { Add20Regular, CheckmarkCircle20Filled, Dismiss24Regular } from '@fluentui/react-icons';
import { api } from '../lib/api';

interface CreateExamModalProps {
    onSuccess: () => void;
}

export const CreateExamModal: React.FC<CreateExamModalProps> = ({ onSuccess }) => {
    const [isOpen, setIsOpen] = useState(false);
    const [selectedTab, setSelectedTab] = useState<string>('manual');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [createdLink, setCreatedLink] = useState<string | null>(null);

    // Form state
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [language, setLanguage] = useState('');
    const [examTier, setExamTier] = useState<'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED'>('INTERMEDIATE');
    const [expiresIn, setExpiresIn] = useState('24');
    const [resumeText, setResumeText] = useState('');
    const [numQuestions, setNumQuestions] = useState('5');
    const [followUpsPerQuestion, setFollowUpsPerQuestion] = useState('1');

    const fileInputRef = useRef<HTMLInputElement>(null);
    const [isParsing, setIsParsing] = useState(false);

    const resetForm = () => {
        setName('');
        setEmail('');
        setLanguage('');
        setExamTier('INTERMEDIATE');
        setExpiresIn('24');
        setResumeText('');
        setNumQuestions('5');
        setFollowUpsPerQuestion('1');
        setError(null);
        setCreatedLink(null);
        if (fileInputRef.current) {
            fileInputRef.current.value = '';
        }
    };

    const handleOpenChange = (e: any, data: any) => {
        setIsOpen(data.open);
        if (!data.open) {
            resetForm();
        }
    };

    const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;

        setIsParsing(true);
        setError(null);

        try {
            const formData = new FormData();
            formData.append('file', file);

            const res = await api.parseResume(formData);
            setLanguage(res.language);
            setResumeText(res.projects_summary);
        } catch (err: any) {
            setError(err.message || 'Failed to parse resume');
        } finally {
            setIsParsing(false);
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError(null);

        try {
            const payload: any = {
                name,
                email,
                expires_in_hours: parseInt(expiresIn, 10),
                num_questions: parseInt(numQuestions, 10),
                follow_ups_per_question: parseInt(followUpsPerQuestion, 10),
                language,
                exam_tier: examTier,
            };

            if (selectedTab === 'resume') {
                payload.resume_text = resumeText || null;
            }

            const res = await api.createAdminSession(payload);

            const link = `${window.location.origin}/exam/${res.session_id}`;
            setCreatedLink(link);
            onSuccess();
        } catch (err: any) {
            setError(err.message || 'Failed to create exam');
        } finally {
            setLoading(false);
        }
    };

    return (
        <Dialog open={isOpen} onOpenChange={handleOpenChange} modalType="alert">
            <DialogTrigger disableButtonEnhancement>
                <Button appearance="primary" icon={<Add20Regular />}>Create Exam</Button>
            </DialogTrigger>
            <DialogSurface className="max-w-xl">
                <form onSubmit={handleSubmit}>
                    <DialogBody>
                        <DialogTitle
                            action={
                                <DialogTrigger action="close">
                                    <Button appearance="subtle" aria-label="close" icon={<Dismiss24Regular />} />
                                </DialogTrigger>
                            }
                        >
                            {createdLink ? 'Exam Created Successfully' : 'Create New Exam'}
                        </DialogTitle>
                        <DialogContent className="flex flex-col gap-4 py-4">
                            {createdLink ? (
                                <div className="flex flex-col gap-4">
                                    <div className="flex flex-col gap-1">
                                        <Label htmlFor="examLink">Send this link to the candidate:</Label>
                                        <div className="flex gap-2">
                                            <Input id="examLink" readOnly value={createdLink} className="flex-1" />
                                            <Button onClick={() => navigator.clipboard.writeText(createdLink)}>Copy</Button>
                                        </div>
                                    </div>
                                </div>
                            ) : (
                                <>
                                    <div className="grid grid-cols-2 gap-4">
                                        <div className="flex flex-col gap-1">
                                            <Label required htmlFor="candidateName">Candidate Name</Label>
                                            <Input id="candidateName" required value={name} onChange={e => setName(e.target.value)} />
                                        </div>
                                        <div className="flex flex-col gap-1">
                                            <Label required htmlFor="candidateEmail">Candidate Email</Label>
                                            <Input id="candidateEmail" type="email" required value={email} onChange={e => setEmail(e.target.value)} />
                                        </div>
                                    </div>
                                    <div className="flex flex-col gap-1">
                                        <Label required htmlFor="validityHours">Validity (Hours)</Label>
                                        <Input id="validityHours" type="number" min="1" required value={expiresIn} onChange={e => setExpiresIn(e.target.value)} />
                                    </div>
                                    <div className="grid grid-cols-2 gap-4 mt-2">
                                        <div className="flex flex-col gap-1">
                                            <Label required htmlFor="numQuestions">Number of Questions</Label>
                                            <Input id="numQuestions" type="number" min="1" max="20" required value={numQuestions} onChange={e => setNumQuestions(e.target.value)} />
                                        </div>
                                        <div className="flex flex-col gap-1">
                                            <Label required htmlFor="followUps">Follow-ups per Question</Label>
                                            <Input id="followUps" type="number" min="0" max="5" required value={followUpsPerQuestion} onChange={e => setFollowUpsPerQuestion(e.target.value)} />
                                        </div>
                                    </div>

                                    <TabList
                                        selectedValue={selectedTab}
                                        onTabSelect={(_, d) => setSelectedTab(d.value as string)}
                                        className="mt-4 w-full"
                                        style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' }}
                                    >
                                        <Tab value="manual">Technology</Tab>
                                        <Tab value="resume">Resume Upload</Tab>
                                    </TabList>

                                    {selectedTab === 'resume' && (
                                        <div className="p-4 rounded bg-neutral-50">
                                            <div className="grid grid-cols-2 gap-4">
                                                <div className="flex flex-col gap-1">
                                                    <Label required htmlFor="resumeUpload">Upload PDF Resume</Label>
                                                    <div className="flex items-center gap-2">
                                                        <input
                                                            id="resumeUpload"
                                                            type="file"
                                                            accept=".pdf"
                                                            ref={fileInputRef}
                                                            onChange={handleFileChange}
                                                            className="block w-full min-w-0 text-sm text-neutral-500 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-brand-50 file:text-brand-700 hover:file:bg-brand-100"
                                                        />
                                                        {isParsing && <Spinner size="small" />}
                                                    </div>
                                                </div>
                                                <div className="flex flex-col gap-1">
                                                    <Label required htmlFor="resumeExamTier">Exam Tier</Label>
                                                    <select
                                                        id="resumeExamTier"
                                                        required
                                                        value={examTier}
                                                        onChange={e => setExamTier(e.target.value as 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED')}
                                                        className="h-8 rounded border border-neutral-300 px-3"
                                                    >
                                                        <option value="BEGINNER">Beginner</option>
                                                        <option value="INTERMEDIATE">Intermediate</option>
                                                        <option value="ADVANCED">Advanced</option>
                                                    </select>
                                                </div>
                                            </div>
                                            {resumeText && !isParsing && !error && (
                                                <div className="text-green-600 text-sm font-medium flex items-center gap-2 mt-2">
                                                    <CheckmarkCircle20Filled /> PDF parsed successfully.
                                                </div>
                                            )}
                                        </div>
                                    )}

                                    {selectedTab === 'manual' && (
                                        <div className="grid grid-cols-2 gap-4">
                                            <div className="flex flex-col gap-1">
                                                <Label required htmlFor="technologyLanguage">Technology / Language</Label>
                                                <Input id="technologyLanguage" required value={language} onChange={e => setLanguage(e.target.value)} />
                                            </div>
                                            <div className="flex flex-col gap-1">
                                                <Label required htmlFor="examTier">Exam Tier</Label>
                                                <select
                                                    id="examTier"
                                                    required
                                                    value={examTier}
                                                    onChange={e => setExamTier(e.target.value as 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED')}
                                                    className="h-8 rounded border border-neutral-300 px-3"
                                                >
                                                    <option value="BEGINNER">Beginner</option>
                                                    <option value="INTERMEDIATE">Intermediate</option>
                                                    <option value="ADVANCED">Advanced</option>
                                                </select>
                                            </div>
                                        </div>
                                    )}

                                    {error && <div className="text-red-500 text-sm mt-2">{error}</div>}
                                </>
                            )}
                        </DialogContent>
                        <DialogActions>
                            {!createdLink && (
                                <>
                                    <DialogTrigger disableButtonEnhancement>
                                        <Button appearance="secondary">Cancel</Button>
                                    </DialogTrigger>
                                    <Button type="submit" appearance="primary" disabled={loading || isParsing}>
                                        {loading ? <Spinner size="tiny" /> : 'Create Exam'}
                                    </Button>
                                </>
                            )}
                        </DialogActions>
                    </DialogBody>
                </form>
            </DialogSurface>
        </Dialog>
    );
};
