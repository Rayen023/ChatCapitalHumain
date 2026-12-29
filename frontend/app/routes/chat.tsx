import { useSearchParams } from "react-router";
import {
  APP_ICONS,
  AppShell,
  COMMON_UI_COPY,
  Composer,
  ComposerNoticeBar,
  ConfirmButton,
  type Language,
  LanguageToggle,
  NEW_CHAT_COPY,
  RelatedAppsPanel,
  type StarterItem,
  Transcript,
  WelcomeView,
  buildTranscriptLabels,
  useChat,
} from "@chatacadien/ui";
import { Check, Search, Send, X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { ChartRenderer, type ChartSpec } from "../components/ChartRenderer";
import {
  type CatalogTopic,
  type DbQuestion,
  QuestionFinder,
} from "../components/QuestionFinder";
import { STRINGS } from "../i18n";

type ChatMode = "direct" | "review";

interface CatalogPayload {
  topics: CatalogTopic[];
  db_questions: DbQuestion[];
  starters: StarterItem[];
  years_range: string;
  schools_count: number;
  questions_count: number;
}

export default function ChatRoute() {
  const [params, setParams] = useSearchParams();
  const language: Language = params.get("lang") === "en" ? "en" : "fr";
  const updateParam = (key: string, value: string) => {
    const updated = new URLSearchParams(params);
    if (value) updated.set(key, value);
    else updated.delete(key);
    setParams(updated, { preventScrollReset: true });
  };
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);
  const mode: ChatMode = params.get("mode") === "review" ? "review" : "direct";
  const [correctionDraft, setCorrectionDraft] = useState("");
  const pendingActionRef = useRef<"approve" | "cancel" | null>(null);
  const lastActionRef = useRef<"approve" | "cancel" | null>(null);
  const [catalog, setCatalog] = useState<CatalogPayload>({
    topics: [],
    db_questions: [],
    starters: [],
    years_range: "2004–2019",
    schools_count: 7,
    questions_count: 52,
  });

  const [loadState, setLoadState] = useState<"loading" | "ready" | "error">(
    "loading",
  );
  const [attempt, retry] = useState(0);
  const strings = STRINGS[language];
  const common = COMMON_UI_COPY[language];

  useEffect(() => {
    setLoadState("loading");
    let cancelled = false;
    fetch(`/api/catalog?lang=${language}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data: CatalogPayload | null) => {
        if (cancelled) return;
        if (!data) throw new Error("Missing data");
        setCatalog(data);
        setLoadState("ready");
      })
      .catch(() => {
        if (!cancelled) setLoadState("error");
      });
    return () => {
      cancelled = true;
    };
  }, [language, attempt]);

  const direct = useChat({
    buildRequestBody: (payload) => ({ ...payload, mode: "direct" }),
  });
  const review = useChat({
    buildRequestBody: (payload) => {
      const action = pendingActionRef.current;
      lastActionRef.current = action;
      pendingActionRef.current = null;
      return { ...payload, mode: "review", ...(action ? { action } : {}) };
    },
  });
  useEffect(() => {
    if (!correctionDraft.trim()) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [correctionDraft]);

  const {
    messages,
    draft,
    setDraft,
    phase,
    isStreaming,
    sendMessage,
    stop,
    regenerate,
    reviseLastFailed,
    reset,
  } = mode === "direct" ? direct : review;

  const triggerReviewAction = (action: "approve" | "cancel", label: string) => {
    if (isStreaming) return;
    pendingActionRef.current = action;
    setCorrectionDraft("");
    void sendMessage(label);
  };

  const handleSubmitCorrection = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = correctionDraft.trim();
    if (!trimmed || isStreaming) return;
    pendingActionRef.current = null;
    setCorrectionDraft("");
    void sendMessage(trimmed);
  };

  const insertQuestion = (question: string) => {
    setDraft((current) =>
      current.trim() ? current + "\n" + question : question,
    );
  };

  return (
    <AppShell
      brandTitle={strings.title}
      logoSrc={APP_ICONS.capitalhumain}
      openMenuLabel={common.openMenu}
      closeMenuLabel={common.close}
      storageKey="chatcapitalhumain.sidebarWidth"
      headerLeft={
        <div
          role="group"
          aria-label="Mode"
          className="flex w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-0.5 text-xs font-medium md:inline-flex md:w-auto"
        >
          <button
            type="button"
            onClick={() => updateParam("mode", "direct")}
            aria-pressed={mode === "direct"}
            className={`flex-1 whitespace-nowrap rounded px-2.5 py-1.5 text-center transition-[background-color,color,box-shadow] duration-150 ease-out md:flex-none ${
              mode === "direct"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-xs)]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {strings.directMode}
          </button>
          <button
            type="button"
            onClick={() => updateParam("mode", "review")}
            aria-pressed={mode === "review"}
            className={`flex-1 whitespace-nowrap rounded px-2.5 py-1.5 text-center transition-[background-color,color,box-shadow] duration-150 ease-out md:flex-none ${
              mode === "review"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-xs)]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {strings.reviewMode}
          </button>
        </div>
      }
      headerRight={
        <LanguageToggle
          language={language}
          onChange={(next) => updateParam("lang", next)}
        />
      }
      sidebarContent={(closeMobile) => (
        <div className="space-y-4">
          <ConfirmButton
            key={mode}
            {...NEW_CHAT_COPY[language]}
            disabled={messages.length === 0}
            onConfirm={() => {
              if (mode === "review") setCorrectionDraft("");
              reset();
              closeMobile();
            }}
          />

          <hr className="border-[var(--border-subtle)]" />

          {loadState === "loading" ? (
            <p role="status">
              {language === "fr" ? "Chargement…" : "Loading…"}
            </p>
          ) : loadState === "error" ? (
            <div role="alert" className="text-sm">
              {language === "fr"
                ? "Chargement impossible. "
                : "Could not load questions. "}
              <button
                className="underline hover:text-[var(--accent)]"
                onClick={() => retry(attempt + 1)}
              >
                {language === "fr" ? "Réessayer" : "Retry"}
              </button>
            </div>
          ) : (
            <QuestionFinder
              topics={catalog.topics}
              dbQuestions={catalog.db_questions}
              strings={strings}
              onSelectQuestion={(q) => {
                insertQuestion(q);
                closeMobile();
              }}
            />
          )}

          <RelatedAppsPanel currentApp="capitalhumain" language={language} />
        </div>
      )}
      sidebarFooter={strings.footerAttribution}
      footer={
        <div className="mx-auto max-w-4xl space-y-2">
          <ComposerNoticeBar language={language} />
          <Composer
            value={draft}
            onChange={setDraft}
            onSubmit={sendMessage}
            onStop={stop}
            isStreaming={isStreaming}
            placeholder={strings.placeholder}
            sendLabel={common.send}
            stopLabel={common.stop}
            language={language}
          />
        </div>
      }
    >
      {messages.length === 0 ? (
        <WelcomeView
          title={strings.title}
          logoSrc={APP_ICONS.capitalhumain}
          subtitle={strings.statsSummary(
            catalog.questions_count,
            catalog.schools_count,
            catalog.years_range,
          )}
          intro={strings.intro}
          starterPrompt={common.starterPrompt}
          starters={loadState === "ready" ? catalog.starters : []}
          onSelectStarter={insertQuestion}
        />
      ) : (
        <Transcript
          key={mode}
          messages={messages}
          phase={phase}
          isStreaming={isStreaming}
          containerClassName="max-w-4xl"
          assistantAvatarSrc={APP_ICONS.capitalhumain}
          userAvatarSrc={APP_ICONS.user}
          assistantName={strings.title}
          labels={buildTranscriptLabels(language, {
            thinking: strings.thinking,
            retrieval: strings.retrieval,
            writing: strings.writing,
            responseEmpty: strings.responseEmpty,
            responseFailed: strings.responseFailed,
          })}
          onRetry={() => {
            if (mode === "review")
              pendingActionRef.current = lastActionRef.current;
            void regenerate();
          }}
          onRevise={reviseLastFailed}
          renderMessageExtras={(msg) => {
            const isLast = messages[messages.length - 1]?.id === msg.id;
            const charts = (msg.charts ?? []) as unknown as ChartSpec[];
            const showConfirmation = Boolean(
              isLast && !isStreaming && msg.confirmation,
            );
            if (charts.length === 0 && !showConfirmation) return null;
            return (
              <div className="space-y-4">
                {charts.map((spec, idx) => (
                  <ChartRenderer
                    key={`${msg.id}-chart-${idx}`}
                    spec={spec}
                    language={language}
                    strings={strings}
                  />
                ))}
                {showConfirmation && (
                  <div className="space-y-3 rounded-md border border-[var(--accent-border)] bg-[var(--accent-soft)]/50 p-3.5">
                    <p
                      role="status"
                      className="text-xs font-medium text-[var(--text-primary)]"
                    >
                      {strings.reviewPrompt}
                    </p>

                    <form
                      onSubmit={handleSubmitCorrection}
                      className="flex flex-col gap-2 sm:flex-row"
                    >
                      <input
                        type="text"
                        name="correction"
                        autoComplete="off"
                        value={correctionDraft}
                        onChange={(e) => setCorrectionDraft(e.target.value)}
                        placeholder={strings.correctionPlaceholder}
                        aria-label={strings.correctionPlaceholder}
                        className="min-w-0 flex-1 rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)]"
                      />
                      <button
                        type="submit"

                        className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] shadow-[var(--shadow-xs)] transition-[background-color,border-color,opacity,transform] duration-150 hover:border-[var(--accent-border)] hover:bg-[var(--bg-subtle)] active:scale-[0.96] disabled:opacity-45"
                      >
                        <Send className="h-3.5 w-3.5 text-[var(--accent)]" />
                        <span>{strings.sendCorrection}</span>
                      </button>
                    </form>

                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          triggerReviewAction("approve", strings.approveAction)
                        }
                        className="inline-flex items-center gap-1.5 rounded bg-[var(--accent)] px-3.5 py-2 text-xs font-medium text-white shadow-[var(--shadow-xs)] transition-[background-color,transform] duration-150 hover:bg-[var(--accent-hover)] active:scale-[0.96]"
                      >
                        <Check className="h-3.5 w-3.5" />
                        <span>{strings.approveAction}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          if (isStreaming) return;
                          pendingActionRef.current = null;
                          setCorrectionDraft("");
                          void sendMessage(strings.similarQuestionsPrompt);
                        }}
                        className="inline-flex items-center gap-1.5 rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-2 text-xs font-medium text-[var(--text-primary)] transition-[background-color,border-color,transform] duration-150 hover:border-[var(--accent-border)] hover:bg-[var(--bg-subtle)] active:scale-[0.96]"
                      >
                        <Search className="h-3.5 w-3.5 text-[var(--accent)]" />
                        <span>{strings.similarQuestionsAction}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          triggerReviewAction("cancel", strings.cancelAction)
                        }
                        className="inline-flex items-center gap-1.5 rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-2 text-xs font-medium text-[var(--text-secondary)] transition-[background-color,transform] duration-150 hover:bg-[var(--bg-subtle)] active:scale-[0.96]"
                      >
                        <X className="h-3.5 w-3.5" />
                        <span>{strings.cancelAction}</span>
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          }}
        />
      )}
    </AppShell>
  );
}
