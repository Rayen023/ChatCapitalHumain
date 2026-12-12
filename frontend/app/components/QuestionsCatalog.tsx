import { CollapsibleCard } from "@chatacadien/ui";
import { ClipboardList } from "lucide-react";
import { useState } from "react";
import type { CapitalStrings } from "../i18n";

export interface CatalogTopic {
  id: number;
  label: string;
  questions: Array<{ question: string; options: string }>;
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

  return (
    <CollapsibleCard
      title={strings.catalogTitle}
      icon={<ClipboardList className="h-4 w-4" />}
      bodyClassName="space-y-2.5 border-t border-[var(--border-subtle)] p-3"
    >
      <div className="flex flex-wrap gap-1.5">
        {topics.map((topic) => (
          <button
            key={topic.id}
            type="button"
            onClick={() => setActiveTopicId(topic.id)}
            className={`rounded-full px-2.5 py-1 text-[0.7rem] font-medium transition-[background-color,color] duration-150 ${
              selectedTopic?.id === topic.id
                ? "bg-[var(--accent)] text-white"
                : "bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {topic.id}. {topic.label}
          </button>
        ))}
      </div>

      <div className="max-h-60 space-y-1.5 overflow-y-auto pr-0.5">
        {selectedTopic?.questions.map((item) => (
          <button
            key={item.question}
            type="button"
            onClick={() => onSelectQuestion(item.question)}
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-page)] px-2.5 py-2 text-left text-xs leading-snug text-[var(--text-primary)] transition-[border-color,background-color] duration-150 hover:border-[var(--accent-border)] hover:bg-[var(--accent-soft)]"
          >
            {item.question}
          </button>
        ))}
      </div>
    </CollapsibleCard>
  );
}
