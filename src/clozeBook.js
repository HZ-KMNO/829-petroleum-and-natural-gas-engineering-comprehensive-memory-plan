// Pure helpers for the 挖空册 (cloze book) page: the whole question bank rendered
// as reveal-on-click cards. Reveal keys are "blockIndex:clozeIndex";
// images are addressed by their block index.

export function clozeKey(blockIndex, clozeIndex) {
  return `${blockIndex}:${clozeIndex}`;
}

export function questionBlankKeys(question) {
  const keys = [];
  (question.blocks ?? []).forEach((block, blockIndex) => {
    if (block.type !== 'paragraph') return;
    (block.clozes ?? []).forEach((cloze, clozeIndex) => {
      keys.push(clozeKey(blockIndex, clozeIndex));
    });
  });
  return keys;
}

export function countQuestionBlanks(question) {
  return (question.blocks ?? []).reduce((total, block) => (
    block.type === 'paragraph' ? total + (block.clozes?.length ?? 0) : total
  ), 0);
}

export function questionImageIndexes(question) {
  const indexes = [];
  (question.blocks ?? []).forEach((block, blockIndex) => {
    if (block.type === 'image') indexes.push(blockIndex);
  });
  return indexes;
}

export function blankKeyMap(questions) {
  return Object.fromEntries(questions.map((question) => [question.id, questionBlankKeys(question)]));
}

export function imageIndexMap(questions) {
  return Object.fromEntries(questions.map((question) => [question.id, questionImageIndexes(question)]));
}

export function plainQuestionText(question) {
  const paragraphs = (question.blocks ?? [])
    .filter((block) => block.type === 'paragraph')
    .map((block) => block.text ?? '');
  return [question.title ?? '', ...paragraphs].join(' ');
}

export function filterClozeQuestions(questions, { search = '', chapter = 'all' } = {}) {
  const query = String(search).trim().toLowerCase();
  return questions.filter((question) => {
    if (chapter !== 'all' && Number(question.chapter?.number) !== Number(chapter)) return false;
    if (!query) return true;
    return `${plainQuestionText(question)} ${question.id}`.toLowerCase().includes(query);
  });
}

export function countRevealed(revealedByQuestion) {
  if (!revealedByQuestion || typeof revealedByQuestion !== 'object') return 0;
  return Object.values(revealedByQuestion).reduce((total, keys) => (
    total + (Array.isArray(keys) ? keys.length : 0)
  ), 0);
}

// A saved reveal record can outlive a question-bank edit. Drop keys that no
// longer point at a real cloze or image so the per-question counters stay honest.
export function sanitizeClozeBook(clozeBook, questions) {
  const blankMap = blankKeyMap(questions);
  const imageMap = imageIndexMap(questions);
  const blanks = {};
  const images = {};

  Object.entries(clozeBook?.blanks ?? {}).forEach(([id, keys]) => {
    const allowed = new Set(blankMap[id] ?? []);
    if (!allowed.size || !Array.isArray(keys)) return;
    const filtered = keys.filter((key) => allowed.has(key));
    if (filtered.length) blanks[id] = filtered;
  });

  Object.entries(clozeBook?.images ?? {}).forEach(([id, indexes]) => {
    const allowed = new Set(imageMap[id] ?? []);
    if (!allowed.size || !Array.isArray(indexes)) return;
    const filtered = indexes.filter((index) => allowed.has(index));
    if (filtered.length) images[id] = filtered;
  });

  return { blanks, images };
}

export function chapterLabel(chapter) {
  if (!chapter) return '综合题';
  if (chapter.label) return chapter.label;
  const number = Number(chapter.number);
  return Number.isInteger(number) && number > 0 ? `第 ${number} 章` : '综合题';
}

export function chapterOptions(questions) {
  const chapters = new Map();
  for (const question of questions) {
    const number = Number(question.chapter?.number);
    if (!Number.isInteger(number) || chapters.has(number)) continue;
    chapters.set(number, {
      number,
      label: chapterLabel(question.chapter),
      title: question.chapter?.title ?? '综合题',
    });
  }
  return [...chapters.values()].sort((left, right) => left.number - right.number);
}
