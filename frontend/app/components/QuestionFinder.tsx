import { useNavigationType, useSearchParams } from "react-router";
import {
  CollapsibleCard,
  SelectMenu,
  type SelectOption,
} from "@chatacadien/ui";
import { Search, X } from "lucide-react";
import { useState, useEffect, useMemo, useRef } from "react";
import type { CapitalStrings } from "../i18n";

export interface CatalogTopic {
  id: number;
  label: string;
  questions: Array<{ question: string; options: string; question_id?: number }>;
}

export interface DbQuestion {
  question: string;
  question_id: number | null;
  topic_id: number | null;
}

interface QuestionFinderProps {
  topics: CatalogTopic[];
  dbQuestions: DbQuestion[];
  strings: CapitalStrings;
  onSelectQuestion: (question: string) => void;
}

interface UnifiedQuestion {
  id: string;
  source: "db" | "form";
  question: string;
  displayBody: string;
  questionId: number | null;
  topicId: number | null;
  searchText: string;
}

function normalizeText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function splitQuestionLabel(text: string): {
  code: string | null;
  questionId: number | null;
  body: string;
} {
  const match = text.match(/^Q(\d+)\s*:\s*(.+)$/s);
  if (!match) {
    return { code: null, questionId: null, body: text };
  }
  return {
    code: `Q${match[1]}`,
    questionId: Number(match[1]),
    body: match[2].trim(),
  };
}

export function QuestionFinder({
  topics,
  dbQuestions,
  strings,
  onSelectQuestion,
}: QuestionFinderProps) {
  const [params, setParams] = useSearchParams();
  const update = (values: Record<string, string>, replace = false) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(values)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { replace, preventScrollReset: true });
  };
  // Keep typing synchronous while the router commits URL changes.
  const navigation = useNavigationType();
  const [query, setText] = useState(params.get("filter") ?? "");
  const setQuery = (filter: string) => {
    setText(filter);
    update({ filter }, true);
  };
  const search = useRef<HTMLInputElement>(null);
  const number = useRef<HTMLInputElement>(null);
  const selectedTopicId = params.has("topic")
    ? Number(params.get("topic"))
    : null;
  const setSelectedTopicId = (id: number | null) =>
    update({ topic: id === null ? "" : String(id) });
  const urlQuestion = (params.get("question") ?? "")
    .replace(/\D/g, "")
    .slice(0, 2);
  const [questionIdInput, setNumber] = useState(urlQuestion);
  const setQuestionIdInput = (question: string) => {
    setNumber(question);
    update({ question }, true);
  };
  useEffect(() => {
    if (navigation === "POP") {
      setText(params.get("filter") ?? "");
      setNumber(urlQuestion);
    }
  }, [navigation, params, urlQuestion]);
  const includeDb = params.get("db") !== "0";
  const includeForm = params.get("form") === "1";
  const setIncludeDb = (checked: boolean) => update({ db: checked ? "" : "0" });
  const setIncludeForm = (checked: boolean) =>
    update({ form: checked ? "1" : "" });
  const topicOptions = useMemo<SelectOption<number | null>[]>(
    () => [
      { value: null, label: strings.allTopics },
      ...topics.map((t) => ({ value: t.id, label: `${t.id} · ${t.label}` })),
    ],
    [topics, strings.allTopics],
  );

  const effectiveTopicId =
    selectedTopicId !== null && topics.some((t) => t.id === selectedTopicId)
      ? selectedTopicId
      : null;

  const formItems = useMemo<UnifiedQuestion[]>(() => {
    return topics.flatMap((topic) =>
      topic.questions.map((item, idx) => {
        const parsed = splitQuestionLabel(item.question);
        const qid = item.question_id ?? parsed.questionId;
        return {
          id: `form-${topic.id}-${qid ?? idx}`,
          source: "form" as const,
          question: item.question,
          displayBody: parsed.body,
          questionId: qid,
          topicId: topic.id,
          searchText: normalizeText(
            `${item.question} ${topic.label} ${qid ? `q${qid} question ${qid}` : ""}`,
          ),
        };
      }),
    );
  }, [topics]);

  const dbItems = useMemo<UnifiedQuestion[]>(() => {
    const topicLabelById = new Map(topics.map((t) => [t.id, t.label]));
    return dbQuestions.map((item, idx) => {
      const topicLabel =
        item.topic_id !== null ? (topicLabelById.get(item.topic_id) ?? "") : "";
      return {
        id: `db-${idx}-${item.question.slice(0, 24)}`,
        source: "db" as const,
        question: item.question,
        displayBody: item.question,
        questionId: item.question_id,
        topicId: item.topic_id,
        searchText: normalizeText(
          `${item.question} ${topicLabel} ${item.question_id ? `q${item.question_id} question ${item.question_id}` : ""}`,
        ),
      };
    });
  }, [dbQuestions, topics]);

  const filteredItems = useMemo(() => {
    const tokens = normalizeText(query).split(/\s+/).filter(Boolean);
    const parsedQid = questionIdInput.trim()
      ? Number(questionIdInput.trim())
      : null;

    const pool: UnifiedQuestion[] = [];
    if (includeDb) pool.push(...dbItems);
    if (includeForm) pool.push(...formItems);

    return pool.filter((item) => {
      if (effectiveTopicId !== null && item.topicId !== effectiveTopicId) {
        return false;
      }
      if (parsedQid !== null && item.questionId !== parsedQid) {
        return false;
      }
      if (
        tokens.length > 0 &&
        !tokens.every((t) => item.searchText.includes(t))
      ) {
        return false;
      }
      return true;
    });
  }, [
    includeDb,
    includeForm,
    dbItems,
    formItems,
    query,
    effectiveTopicId,
    questionIdInput,
  ]);

  const hasFilters = Boolean(
    query.trim() || effectiveTopicId !== null || questionIdInput.trim(),
  );
  const bothSourcesSelected = includeDb && includeForm;

  const handleClearFilters = () => {
    search.current?.focus();
    setText("");
    setNumber("");
    update({ filter: "", topic: "", question: "" });
  };

  return (
    <CollapsibleCard
      defaultOpen={hasFilters || includeForm || !includeDb}
      title={strings.findQuestion}
      icon={<Search className="h-4 w-4" />}
      badge={
        <span className="tabular-nums rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[0.7rem] font-medium text-[var(--text-secondary)]">
          {filteredItems.length}
        </span>
      }
      bodyClassName="space-y-2.5 border-t border-[var(--border-subtle)] p-3"
    >
      <div className="space-y-2">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
          <input
            type="text"
            ref={search}
            name="filter"
            autoComplete="off"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={strings.searchPlaceholder}
            aria-label={strings.searchPlaceholder}
            className="w-full rounded border border-[var(--border-strong)] bg-[var(--bg-page)] py-1.5 pr-7 pl-8 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-[border-color] duration-150 ease-out focus:border-[var(--accent)]"
          />
          {query && (
            <button
              type="button"
              onClick={() => {
                search.current?.focus();
                setQuery("");
              }}
              aria-label={strings.clearSearch + " " + strings.searchPlaceholder}
              className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-1 text-[var(--text-muted)] transition-[background-color,color] duration-150 ease-out hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </div>

        <SelectMenu
          options={topicOptions}
          value={effectiveTopicId}
          onChange={setSelectedTopicId}
          ariaLabel={strings.allTopics}
        />

        <div className="relative">
          <input
            type="text"
            inputMode="numeric"
            maxLength={2}
            ref={number}
            name="question"
            autoComplete="off"
            value={questionIdInput}
            onChange={(e) =>
              setQuestionIdInput(e.target.value.replace(/\D/g, "").slice(0, 2))
            }
            placeholder={strings.questionNumberPlaceholder}
            aria-label={strings.questionNumberLabel}
            className="tabular-nums w-full rounded border border-[var(--border-strong)] bg-[var(--bg-page)] py-1.5 pr-7 pl-2.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-[border-color] duration-150 ease-out focus:border-[var(--accent)]"
          />
          {questionIdInput && (
            <button
              type="button"
              onClick={() => {
                number.current?.focus();
                setQuestionIdInput("");
              }}
              aria-label={
                strings.clearSearch + " " + strings.questionNumberLabel
              }
              className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-1 text-[var(--text-muted)] transition-[background-color,color] duration-150 ease-out hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </div>

        <div className="space-y-1.5 rounded border border-[var(--border-subtle)] bg-[var(--bg-page)] px-2.5 py-2">
          <label className="flex cursor-pointer items-center justify-between gap-2 text-xs text-[var(--text-primary)]">
            <span className="flex items-center gap-2">
              <input
                type="checkbox"
                name="db"
                checked={includeDb}
                onChange={(e) => setIncludeDb(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-[var(--border-strong)] accent-[var(--accent)]"
              />
              <span>{strings.dbQuestionsSource}</span>
            </span>
            <span className="tabular-nums text-[0.68rem] text-[var(--text-muted)]">
              {dbItems.length}
            </span>
          </label>
          <label className="flex cursor-pointer items-center justify-between gap-2 text-xs text-[var(--text-primary)]">
            <span className="flex items-center gap-2">
              <input
                type="checkbox"
                name="form"
                checked={includeForm}
                onChange={(e) => setIncludeForm(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-[var(--border-strong)] accent-[var(--accent)]"
              />
              <span>{strings.formQuestionsSource}</span>
            </span>
            <span className="tabular-nums text-[0.68rem] text-[var(--text-muted)]">
              {formItems.length}
            </span>
          </label>
        </div>
      </div>

      <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-2.5">
        <div className="flex items-center justify-between gap-2 text-[0.7rem] text-[var(--text-muted)]">
          <span role="status" className="tabular-nums font-medium">
            {strings.resultsCount(filteredItems.length)}
          </span>
          {hasFilters && (
            <button
              type="button"
              onClick={handleClearFilters}
              className="rounded px-1.5 py-0.5 font-medium text-[var(--text-secondary)] transition-[background-color,color] duration-150 ease-out hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
            >
              {strings.clearSearch}
            </button>
          )}
        </div>

        <div className="max-h-72 space-y-1.5 overflow-y-auto pr-0.5">
          {!includeDb && !includeForm ? (
            <p className="py-1 text-xs text-[var(--text-muted)]">
              {strings.noSourceSelected}
            </p>
          ) : filteredItems.length === 0 ? (
            <p className="py-1 text-xs text-[var(--text-muted)]">
              {strings.noSearchResults}
            </p>
          ) : (
            filteredItems.map((item) => (
              <button
                key={item.id}
                style={{
                  contentVisibility: "auto",
                  containIntrinsicBlockSize: "auto 56px",
                }}
                type="button"
                onClick={() => onSelectQuestion(item.question)}
                className="flex w-full items-start gap-2 rounded border border-[var(--border-subtle)] bg-[var(--bg-page)] px-2.5 py-2 text-left text-xs leading-snug text-[var(--text-primary)] transition-[border-color,background-color] duration-150 ease-out hover:border-[var(--accent-border)] hover:bg-[var(--accent-soft)]"
              >
                {item.questionId !== null && (
                  <span className="tabular-nums mt-0.5 shrink-0 rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[0.65rem] font-semibold text-[var(--accent)]">
                    Q{item.questionId}
                  </span>
                )}
                <span className="min-w-0 flex-1 wrap-anywhere">
                  {item.displayBody}
                </span>
                {bothSourcesSelected && (
                  <span className="mt-0.5 shrink-0 rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[0.62rem] font-medium text-[var(--text-muted)]">
                    {item.source === "db"
                      ? strings.dbSourceTag
                      : strings.formSourceTag}
                  </span>
                )}
              </button>
            ))
          )}
        </div>
      </div>
    </CollapsibleCard>
  );
}
