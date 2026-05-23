import { useState } from 'react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';

interface NeedsInfoDialogProps {
  open: boolean;
  questions: string[];
  onSubmit: (answers: string) => void;
  onClose: () => void;
}

export function NeedsInfoDialog({ open, questions, onSubmit, onClose }: NeedsInfoDialogProps) {
  const [answers, setAnswers] = useState<string[]>(questions.map(() => ''));

  const handleSubmit = () => {
    const combined = questions
      .map((q, i) => `Q: ${q}\nA: ${answers[i] || ''}`)
      .join('\n\n');
    onSubmit(combined);
  };

  const allFilled = answers.every((a) => a.trim().length > 0);

  return (
    <Modal open={open} title="Additional information needed" onClose={onClose}>
      <div className="space-y-4">
        <p className="text-sm text-neutral-400">
          Please provide the following details so I can give you an accurate response.
        </p>
        {questions.map((q, i) => (
          <div key={i} className="space-y-1.5">
            <label className="block text-sm font-medium text-neutral-300">{q}</label>
            <textarea
              value={answers[i]}
              onChange={(e) => {
                const next = [...answers];
                next[i] = e.target.value;
                setAnswers(next);
              }}
              placeholder="Type your answer..."
              rows={2}
              className="w-full resize-none rounded-lg border border-neutral-700 bg-neutral-800 px-3 py-2 text-sm text-neutral-100 placeholder:text-neutral-500 focus:outline-none focus:ring-2 focus:ring-accent-500/40 focus:border-accent-500 transition-colors"
            />
          </div>
        ))}
        <div className="flex gap-3 pt-2">
          <Button variant="secondary" onClick={onClose} className="flex-1">
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={!allFilled} className="flex-1">
            Submit
          </Button>
        </div>
      </div>
    </Modal>
  );
}
