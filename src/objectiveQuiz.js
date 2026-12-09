const OBJECTIVE_ID_PATTERN = /^[a-z0-9][a-z0-9-]{0,63}$/u;

export const OBJECTIVE_TYPE_OPTIONS = [
  { id: 'all', label: '全部' },
  { id: 'true-false', label: '判断题' },
  { id: 'single-choice', label: '选择题' },
];

export function objectiveTypeLabel(type) {
  if (type === 'true-false') return '判断题';
  if (type === 'single-choice') return '选择题';
  return '客观题';
}

export function isRecord(value) {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

export function judgeObjectiveAnswer(question, choice) {
  return Boolean(question) && choice === question.answer;
}

export function filterObjectiveQuestions(questions, type = 'all') {
  if (!Array.isArray(questions)) return [];
  if (type === 'all') return [...questions];
  return questions.filter((question) => question?.type === type);
}

export function objectivePaperOptions(questions) {
  const papers = [];
  for (const question of questions) {
    if (question?.paper && !papers.includes(question.paper)) papers.push(question.paper);
  }
  return [
    { id: 'all', label: '全部试卷' },
    ...papers.map((paper) => ({ id: paper, label: paper })),
  ];
}

export function shuffleQuestions(questions, random = Math.random) {
  const copy = [...questions];
  for (let index = copy.length - 1; index > 0; index -= 1) {
    const swap = Math.floor(random() * (index + 1));
    [copy[index], copy[swap]] = [copy[swap], copy[index]];
  }
  return copy;
}

function nonNegativeInteger(value, fallback = 0) {
  const number = Number(value);
  return Number.isFinite(number) ? Math.max(0, Math.trunc(number)) : fallback;
}

export function normalizeObjectiveQuiz(value) {
  const source = isRecord(value) ? value : {};
  const stats = {};
  if (isRecord(source.stats)) {
    for (const [id, item] of Object.entries(source.stats)) {
      if (!OBJECTIVE_ID_PATTERN.test(id) || !isRecord(item)) continue;
      const attempts = nonNegativeInteger(item.attempts);
      if (!attempts) continue;
      stats[id] = {
        attempts,
        correct: Math.min(attempts, nonNegativeInteger(item.correct)),
        wrong: Math.min(attempts, nonNegativeInteger(item.wrong)),
        lastCorrect: Boolean(item.lastCorrect),
      };
    }
  }
  const wrong = Array.isArray(source.wrong)
    ? [...new Set(source.wrong
      .map((id) => String(id))
      .filter((id) => OBJECTIVE_ID_PATTERN.test(id) && Boolean(stats[id])))]
    : [];
  return { stats, wrong };
}

export function recordObjectiveAnswer(quiz, questionId, correct) {
  const base = normalizeObjectiveQuiz(quiz);
  const id = String(questionId);
  if (!OBJECTIVE_ID_PATTERN.test(id)) return base;
  const previous = base.stats[id] ?? { attempts: 0, correct: 0, wrong: 0, lastCorrect: false };
  const stats = {
    ...base.stats,
    [id]: {
      attempts: previous.attempts + 1,
      correct: previous.correct + (correct ? 1 : 0),
      wrong: previous.wrong + (correct ? 0 : 1),
      lastCorrect: Boolean(correct),
    },
  };
  const wrong = correct
    ? base.wrong.filter((item) => item !== id)
    : [...new Set([...base.wrong, id])];
  return { stats, wrong };
}

export function objectiveSummary(questions, quiz) {
  const list = Array.isArray(questions) ? questions : [];
  const normalized = normalizeObjectiveQuiz(quiz);
  const ids = new Set(list.map((question) => question.id));
  let answered = 0;
  let attempts = 0;
  let correct = 0;
  for (const [id, item] of Object.entries(normalized.stats)) {
    if (!ids.has(id)) continue;
    answered += 1;
    attempts += item.attempts;
    correct += item.correct;
  }
  return {
    total: list.length,
    answered,
    wrong: normalized.wrong.filter((id) => ids.has(id)).length,
    attempts,
    correct,
    accuracy: attempts ? Math.round(correct / attempts * 100) : 0,
  };
}

export function objectiveAnswerLabel(question) {
  if (!question) return '';
  if (question.type === 'true-false') return question.answer ? '正确（√）' : '错误（×）';
  const option = (question.options ?? []).find((item) => item.key === question.answer);
  return option ? `${option.key}. ${option.text}` : String(question.answer ?? '');
}

export function buildObjectiveSession(questions, quiz, {
  type = 'all',
  paper = 'all',
  wrongOnly = false,
  shuffle = false,
  random = Math.random,
} = {}) {
  let pool = filterObjectiveQuestions(questions, type);
  if (paper !== 'all') pool = pool.filter((question) => question.paper === paper);
  if (wrongOnly) {
    const wrongIds = new Set(normalizeObjectiveQuiz(quiz).wrong);
    pool = pool.filter((question) => wrongIds.has(question.id));
  }
  return shuffle ? shuffleQuestions(pool, random) : pool;
}
