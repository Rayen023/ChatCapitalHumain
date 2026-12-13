import { CollapsibleCard, SelectMenu, type SelectOption } from "@chatacadien/ui";
import { Search } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import type { CapitalStrings } from "../i18n";
import type { CatalogTopic } from "./QuestionsCatalog";

interface QuestionFinderProps {
  topics: CatalogTopic[];
  strings: CapitalStrings;
  onSelectQuestion: (question: string) => void;
}

interface SearchResult {
  content: string;
  metadata?: Record<string, unknown>;
}

export function QuestionFinder({
  topics,
  strings,
  onSelectQuestion,
}: QuestionFinderProps) {
  const [query, setQuery] = useState("");
  const [selectedTopic, setSelectedTopic] = useState<string | null>(null);
  const [questionId, setQuestionId] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [searching, setSearching] = useState(false);

  const topicOptions = useMemo<SelectOption<string | null>[]>(
    () => [
      { value: null, label: strings.allTopics },
      ...topics.map((t) => ({ value: t.label, label: `${t.id} · ${t.label}` })),
    ],
    [topics, strings.allTopics],
  );

  const effectiveTopic =
    selectedTopic && topics.some((t) => t.label === selectedTopic)
      ? selectedTopic
      : null;

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (searching) return;

    const trimmedQuery = query.trim();
    const parsedQid = questionId.trim() ? Number(questionId.trim()) : null;
    if (!trimmedQuery && !effectiveTopic && !parsedQid) {
      return;
    }

    setSearching(true);
    try {
      const response = await fetch("/api/questions/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: trimmedQuery,
          topic: effectiveTopic,
          question_id:
            parsedQid && parsedQid >= 1 && parsedQid <= 52 ? parsedQid : null,
        }),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      setResults(Array.isArray(data.results) ? data.results : []);
    } catch {
      setResults([]);
    } finally {
      setSearching(false);
    }
  };

  return (
    <CollapsibleCard
      title={strings.findQuestion}
      icon={<Search className="h-4 w-4" />}
      defaultOpen
      bodyClassName="space-y-3 border-t border-[var(--border-subtle)] p-3"
    >
      <form onSubmit={handleSubmit} className="space-y-2">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={strings.searchPlaceholder}
          aria-label={strings.searchPlaceholder}
          className="w-full rounded border border-[var(--border-strong)] bg-[var(--bg-page)] px-3 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
        />

        <SelectMenu
          options={topicOptions}
          value={effectiveTopic}
          onChange={setSelectedTopic}
          ariaLabel={strings.allTopics}
        />

        <input
          type="text"
          inputMode="numeric"
          maxLength={2}
          value={questionId}
          onChange={(e) =>
            setQuestionId(e.target.value.replace(/\D/g, "").slice(0, 2))
          }
          placeholder={strings.questionNumberPlaceholder}
          aria-label={strings.questionNumberPlaceholder}
          className="tabular-nums w-full rounded border border-[var(--border-strong)] bg-[var(--bg-page)] px-3 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
        />

        <button
          type="submit"
          disabled={searching}
          className="w-full rounded bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-white transition-[background-color,opacity,transform] duration-150 hover:bg-[var(--accent-hover)] active:scale-[0.98] disabled:opacity-50"
        >
          {searching ? strings.searching : strings.searchButton}
        </button>
      </form>

      {results !== null && (
        <div className="max-h-52 space-y-1.5 overflow-y-auto pr-0.5">
          {results.length === 0 ? (
            <p className="py-1 text-xs text-[var(--text-muted)]">
              {strings.noSearchResults}
            </p>
          ) : (
            results.map((item, idx) => (
              <button
                key={`${idx}-${item.content.slice(0, 24)}`}
                type="button"
                onClick={() => onSelectQuestion(item.content)}
                className="w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-page)] px-2.5 py-2 text-left text-xs leading-snug text-[var(--text-primary)] transition-[border-color,background-color] duration-150 hover:border-[var(--accent-border)] hover:bg-[var(--accent-soft)]"
              >
                {item.content}
              </button>
            ))
          )}
        </div>
      )}
    </CollapsibleCard>
  );
}
