import { CollapsibleCard, SelectMenu, type SelectOption } from "@chatacadien/ui";
import { ClipboardList } from "lucide-react";
import { useMemo, useState } from "react";
import type { CapitalStrings } from "../i18n";

export interface CatalogTopic {
  id: number;
  label: string;
  questions: Array<{ question: string; options: string }>;
}

export function splitQuestionLabel(text: string): {
  code: string | null;
  body: string;
} {
  const match = text.match(/^(Q\d+)\s*:\s*(.+)$/s);
  if (!match) {
    return { code: null, body: text };
  }
  return { code: match[1], body: match[2].trim() };
}

interface QuestionsCatalogProps {
  topics: CatalogTopic[];
  strings: CapitalStrings;
  onSelectQuestion: (question: string) => void;
}

export function QuestionsCatalog({
  topics,
  strings,
  onSelectQuestion,
}: QuestionsCatalogProps) {
  const [activeTopicId, setActiveTopicId] = useState<number>(
    topics[0]?.id ?? 1,
  );

  const selectedTopic =
    topics.find((t) => t.id === activeTopicId) ?? topics[0];

  const totalQuestions = useMemo(
    () => topics.reduce((sum, topic) => sum + topic.questions.length, 0),
    [topics],
  );

  const topicOptions = useMemo<SelectOption<number>[]>(
    () =>
      topics.map((topic) => ({
        value: topic.id,
        label: `${topic.id} · ${topic.label} (${topic.questions.length})`,
      })),
    [topics],
  );

  return (
    <CollapsibleCard
      title={strings.catalogTitle}
      icon={<ClipboardList className="h-4 w-4" />}
      badge={
        <span className="tabular-nums rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[0.7rem] font-medium text-[var(--text-secondary)]">
          {totalQuestions || 52}
        </span>
      }
      bodyClassName="space-y-2.5 border-t border-[var(--border-subtle)] p-3"
    >
      {topicOptions.length > 0 && selectedTopic && (
        <div className="space-y-1.5">
          <SelectMenu
            options={topicOptions}
            value={selectedTopic.id}
            onChange={setActiveTopicId}
            ariaLabel={strings.catalogTitle}
          />
          <p className="tabular-nums px-0.5 text-[0.7rem] text-[var(--text-muted)]">
            {strings.topicQuestionsCount(selectedTopic.questions.length)}
          </p>
        </div>
      )}

      <div className="max-h-60 space-y-1.5 overflow-y-auto pr-0.5">
        {selectedTopic?.questions.map((item) => {
          const { code, body } = splitQuestionLabel(item.question);
          return (
            <button
              key={item.question}
              type="button"
              onClick={() => onSelectQuestion(item.question)}
              className="flex w-full items-start gap-2 rounded border border-[var(--border-subtle)] bg-[var(--bg-page)] px-2.5 py-2 text-left text-xs leading-snug text-[var(--text-primary)] transition-[border-color,background-color] duration-150 ease-out hover:border-[var(--accent-border)] hover:bg-[var(--accent-soft)]"
            >
              {code && (
                <span className="tabular-nums mt-0.5 shrink-0 rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[0.65rem] font-semibold text-[var(--accent)]">
                  {code}
                </span>
              )}
              <span className="min-w-0 flex-1">{body}</span>
            </button>
          );
        })}
      </div>
    </CollapsibleCard>
  );
}
