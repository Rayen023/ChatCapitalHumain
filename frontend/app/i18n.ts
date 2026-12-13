import type { Language } from "@chatacadien/ui";

export interface CapitalStrings {
  title: string;
  intro: string;
  directMode: string;
  reviewMode: string;
  placeholder: string;
  findQuestion: string;
  searchPlaceholder: string;
  allTopics: string;
  questionNumberPlaceholder: string;
  questionNumberLabel: string;
  dbQuestionsSource: string;
  formQuestionsSource: string;
  dbSourceTag: string;
  formSourceTag: string;
  clearSearch: string;
  resultsCount: (count: number) => string;
  noSearchResults: string;
  noSourceSelected: string;
  footerAttribution: string;
  thinking: string;
  retrieval: string;
  writing: string;
  responseEmpty: string;
  responseFailed: string;
  approveAction: string;
  cancelAction: string;
  reviewPrompt: string;
  correctionPlaceholder: string;
  sendCorrection: string;
  similarQuestionsAction: string;
  similarQuestionsPrompt: string;
  chartDataLabel: string;
  seriesLabel: string;
  categoryLabel: string;
  valueLabel: string;
  missingValue: string;
  statsSummary: (questions: number, schools: number, years: string) => string;
}

export const STRINGS: Record<Language, CapitalStrings> = {
  fr: {
    title: "Capital Humain",
    intro:
      "Analysez les enquêtes étudiantes acadiennes (2004–2019) menées auprès de sept écoles du Canada atlantique. Comparez les résultats par école, année, questionnaire ou sexe.",
    directMode: "Réponse directe",
    reviewMode: "Valider avant l’analyse",
    placeholder: "Ex. Comparez les résultats de la Q6 par année…",
    findQuestion: "Trouver une question",
    searchPlaceholder: "Mots-clés ou question…",
    allTopics: "Tous les thèmes",
    questionNumberPlaceholder: "Ex. 6…",
    questionNumberLabel: "Numéro de question (1–52)",
    dbQuestionsSource: "Exemples de questions",
    formQuestionsSource: "Questions du sondage",
    dbSourceTag: "Ex.",
    formSourceTag: "Sondage",
    clearSearch: "Effacer",
    resultsCount: (count) =>
      count === 1 ? "1 résultat" : `${count.toLocaleString("fr-CA")} résultats`,
    noSearchResults: "Aucune question trouvée pour cette recherche.",
    noSourceSelected: "Sélectionnez au moins une source de questions.",
    footerAttribution:
      "© 2025 Rayen Ghali et Sid Ahmed Selouani. Tous droits réservés.",
    thinking: "Analyse de la demande…",
    retrieval: "Interrogation de la base de données…",
    writing: "Préparation des résultats…",
    responseEmpty:
      "Aucune réponse n’a été produite. Précisez la question, l’école ou la période.",
    responseFailed:
      "L’analyse n’a pas pu aboutir. Réessayez ou modifiez votre question.",
    approveAction: "Lancer l’analyse",
    cancelAction: "Annuler",
    reviewPrompt: "Votre validation est attendue avant de lancer l’analyse.",
    correctionPlaceholder:
      "Proposer une correction (ex. utiliser uniquement Q6)…",
    sendCorrection: "Corriger",
    similarQuestionsAction: "Questions similaires",
    similarQuestionsPrompt:
      "Rechercher des questions similaires qui pourraient répondre à ma demande.",
    chartDataLabel: "Données du graphique",
    seriesLabel: "Série",
    categoryLabel: "Catégorie",
    valueLabel: "Valeur",
    missingValue: "Donnée manquante",
    statsSummary: (q, s, y) =>
      `${q.toLocaleString("fr-CA")} questions · ${s.toLocaleString("fr-CA")} écoles · ${y}`,
  },
  en: {
    title: "Capital Humain",
    intro:
      "Analyze Acadian student surveys (2004–2019) across seven schools in Atlantic Canada. Compare aggregate results by school, year, questionnaire, or gender.",
    directMode: "Direct answer",
    reviewMode: "Review before analysis",
    placeholder: "E.g. Compare Q6 results by year…",
    findQuestion: "Find a question",
    searchPlaceholder: "Keywords or question…",
    allTopics: "All topics",
    questionNumberPlaceholder: "E.g. 6…",
    questionNumberLabel: "Question number (1–52)",
    dbQuestionsSource: "Example questions",
    formQuestionsSource: "Survey questions",
    dbSourceTag: "Ex.",
    formSourceTag: "Survey",
    clearSearch: "Clear",
    resultsCount: (count) =>
      count === 1 ? "1 result" : `${count.toLocaleString("en-CA")} results`,
    noSearchResults: "No matching survey questions found.",
    noSourceSelected: "Select at least one question source.",
    footerAttribution:
      "© 2025 Rayen Ghali and Sid Ahmed Selouani. All rights reserved.",
    thinking: "Analyzing request…",
    retrieval: "Querying survey database…",
    writing: "Preparing results…",
    responseEmpty:
      "No response was produced. Try specifying the question, school, or year.",
    responseFailed:
      "The analysis could not finish. Retry or edit your question.",
    approveAction: "Run analysis",
    cancelAction: "Cancel",
    reviewPrompt: "Your approval is needed before running the analysis.",
    correctionPlaceholder: "Suggest a correction (e.g. use Q6 only)…",
    sendCorrection: "Send correction",
    similarQuestionsAction: "Similar questions",
    similarQuestionsPrompt:
      "Search for similar questions that could answer my request.",
    chartDataLabel: "Chart data",
    seriesLabel: "Series",
    categoryLabel: "Category",
    valueLabel: "Value",
    missingValue: "Missing data",
    statsSummary: (q, s, y) =>
      `${q.toLocaleString("en-CA")} questions · ${s.toLocaleString("en-CA")} schools · ${y}`,
  },
};
