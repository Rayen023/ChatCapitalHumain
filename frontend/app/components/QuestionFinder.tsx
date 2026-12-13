import { CollapsibleCard, SelectMenu, type SelectOption } from "@chatacadien/ui";
import { Search, X } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import type { CapitalStrings } from "../i18n";
import { type CatalogTopic, splitQuestionLabel } from "./QuestionsCatalog";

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

  const hasCriteria = Boolean(
    query.trim() || effectiveTopic || questionId.trim(),
  );

  const handleClear = () => {
    setQuery("");
    setSelectedTopic(null);
    setQuestionId("");
    setResults(null);
  };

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
      bodyClassName="space-y-2.5 border-t border-[var(--border-subtle)] p-3"
    >
      <form onSubmit={handleSubmit} className="space-y-2">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={strings.searchPlaceholder}
            aria-label={strings.searchPlaceholder}
            className="w-full rounded border border-[var(--border-strong)] bg-[var(--bg-page)] py-1.5 pr-7 pl-8 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-[border-color] duration-150 ease-out focus:border-[var(--accent)] focus:outline-none"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label={strings.clearSearch}
              className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-1 text-[var(--text-muted)] transition-[background-color,color] duration-150 ease-out hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </div>

        <SelectMenu
          options={topicOptions}
          value={effectiveTopic}
          onChange={setSelectedTopic}
          ariaLabel={strings.allTopics}
        />

        <div className="flex items-center gap-2">
          <input
            type="text"
            inputMode="numeric"
            maxLength={2}
            value={questionId}
            onChange={(e) =>
              setQuestionId(e.target.value.replace(/\D/g, "").slice(0, 2))
            }
            placeholder={strings.questionNumberPlaceholder}
            aria-label={strings.questionNumberLabel}
            className="tabular-nums w-24 shrink-0 rounded border border-[var(--border-strong)] bg-[var(--bg-page)] px-2.5 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-[border-color] duration-150 ease-out focus:border-[var(--accent)] focus:outline-none"
          />

          <button
            type="submit"
            disabled={searching || !hasCriteria}
            className="min-w-0 flex-1 rounded bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-white transition-[background-color,opacity,transform] duration-150 ease-out hover:bg-[var(--accent-hover)] active:scale-[0.96] disabled:opacity-45"
          >
            {searching ? strings.searching : strings.searchButton}
          </button>
        </div>
      </form>

      {results !== null && (
        <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-2.5">
          <div className="flex items-center justify-between gap-2 text-[0.7rem] text-[var(--text-muted)]">
            <span className="tabular-nums font-medium">
              {strings.resultsCount(results.length)}
            </span>
            <button
              type="button"
              onClick={handleClear}
              className="rounded px-1.5 py-0.5 font-medium text-[var(--text-secondary)] transition-[background-color,color] duration-150 ease-out hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
            >
              {strings.clearSearch}
            </button>
          </div>

          <div className="max-h-52 space-y-1.5 overflow-y-auto pr-0.5">
            {results.length === 0 ? (
              <p className="py-1 text-xs text-[var(--text-muted)]">
                {strings.noSearchResults}
              </p>
            ) : (
              results.map((item, idx) => {
                const { code, body } = splitQuestionLabel(item.content);
                return (
                  <button
                    key={`${idx}-${item.content.slice(0, 24)}`}
                    type="button"
                    onClick={() => onSelectQuestion(item.content)}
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
              })
            )}
          </div>
        </div>
      )}
    </CollapsibleCard>
  );
}
