import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import questionBank from '../../public/data/questions.json';
import { ClozeBookPage } from './ClozeBookPage';
import {
  blankKeyMap,
  chapterLabel,
  chapterOptions,
  countQuestionBlanks,
  countRevealed,
  filterClozeQuestions,
  imageIndexMap,
  plainQuestionText,
  questionBlankKeys,
  questionImageIndexes,
  sanitizeClozeBook,
} from '../clozeBook';

const questions = questionBank.questions;
const questionById = (id) => questions.find((question) => question.id === id);

const renderClozeBook = (overrides = {}) => renderToStaticMarkup(
  <ClozeBookPage
    questions={questions}
    clozeBook={{ blanks: {}, images: {} }}
    onChangeClozeBook={() => {}}
    {...overrides}
  />,
);

describe('cloze book helpers', () => {
  it('lists every cloze range of a question as block:cloze keys', () => {
    const question = questionById(1);
    const keys = questionBlankKeys(question);

    expect(keys).toHaveLength(12);
    expect(keys[0]).toBe('1:0');
    expect(keys[keys.length - 1]).toBe('3:2');
    expect(countQuestionBlanks(question)).toBe(12);
  });

  it('sizes reveal maps from the whole bank', () => {
    const blanks = blankKeyMap(questions);
    const images = imageIndexMap(questions);
    const total = Object.values(blanks).reduce((sum, keys) => sum + keys.length, 0);

    expect(total).toBe(3301);
    expect(Object.keys(blanks)).toHaveLength(369);
    expect(images[9]).toEqual([2]);
    expect(questionImageIndexes(questionById(9))).toEqual([2]);
  });

  it('counts revealed keys while ignoring malformed entries', () => {
    expect(countRevealed({ 1: ['0:0', '0:1'], 2: ['1:0'] })).toBe(3);
    expect(countRevealed({ 1: 'broken', 2: null })).toBe(0);
    expect(countRevealed(null)).toBe(0);
  });

  it('filters by chapter and by text or answer keywords', () => {
    expect(filterClozeQuestions(questions, { chapter: 1 })).toHaveLength(37);
    expect(filterClozeQuestions(questions, { chapter: 3 })).toHaveLength(110);
    expect(filterClozeQuestions(questions, { chapter: 4 })).toHaveLength(39);
    expect(filterClozeQuestions(questions, { chapter: 5 })).toHaveLength(48);
    expect(filterClozeQuestions(questions, { search: '孔隙和喉道' }).map((question) => question.id)).toContain(1);
    expect(filterClozeQuestions(questions, { search: '369' }).map((question) => question.id)).toContain(369);
    expect(filterClozeQuestions(questions, { search: '绝对不存在的内容' })).toHaveLength(0);
  });

  it('keeps the question title in the searchable text', () => {
    const question = questionById(3);
    expect(plainQuestionText(question)).toContain(question.title);
  });

  it('lists textbook chapters in order', () => {
    const chapters = chapterOptions(questions);
    expect(chapters.map((chapter) => chapter.number)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(chapters.map((chapter) => chapter.label)).toEqual([
      '第一部分', '第二部分', '第三部分', '第四部分（上）', '第四部分（下）', '第五部分',
    ]);
  });

  it('falls back to the old chapter label when a chapter has no label', () => {
    expect(chapterLabel({ number: 2, title: '钻井工程' })).toBe('第 2 章');
    expect(chapterLabel({ number: 2, title: '钻井工程', label: '第二部分' })).toBe('第二部分');
    expect(chapterLabel(null)).toBe('综合题');
  });

  it('drops saved reveal keys that no longer exist in the bank', () => {
    const cleaned = sanitizeClozeBook({
      blanks: { 1: ['1:0', '0:0'], 999: ['0:0'] },
      images: { 9: [2, 1], 1: [2] },
    }, questions);

    expect(cleaned.blanks).toEqual({ 1: ['1:0'] });
    expect(cleaned.images).toEqual({ 9: [2] });
  });
});

describe('cloze book page', () => {
  it('renders the whole bank as one card per question with blank controls', () => {
    const markup = renderClozeBook();
    const blankCount = (markup.match(/aria-label="显示此处答案"/g) ?? []).length;

    expect(markup).toContain('挖空册');
    expect(markup).toContain('第 1 题');
    expect(markup).toContain('第 369 题');
    expect(blankCount).toBe(3301);
    expect(markup).toContain('aria-label="显示公式图片"');
    expect(markup).toContain('全部显示');
    expect(markup).toContain('全部隐藏');
  });

  it('restores saved reveal records and keeps them togglable', () => {
    const markup = renderClozeBook({
      clozeBook: { blanks: { 1: ['1:0'] }, images: { 9: [2] } },
    });

    expect((markup.match(/is-revealed/g) ?? [])).toHaveLength(1);
    expect(markup).toContain('class="question-image" src="/media/image1.jpeg"');
    expect(markup).toContain('aria-pressed="true"');
  });

  it('shows a per-question revealed counter', () => {
    const markup = renderClozeBook({ clozeBook: { blanks: { 1: ['1:0', '1:1'] }, images: {} } });

    expect(markup).toContain('2 / 12');
  });

  it('renders an empty state when the search finds nothing', () => {
    const markup = renderClozeBook({ initialSearch: '绝对不存在的内容' });

    expect(markup).toContain('没有找到符合条件的题目');
  });
});
