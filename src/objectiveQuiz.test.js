import { describe, expect, it } from 'vitest';
import objectiveBank from '../public/data/objective-questions.json';
import {
  buildObjectiveSession,
  judgeObjectiveAnswer,
  normalizeObjectiveQuiz,
  objectiveAnswerLabel,
  objectivePaperOptions,
  objectiveSummary,
  recordObjectiveAnswer,
} from './objectiveQuiz';

const questions = objectiveBank.questions;

describe('objective question bank', () => {
  it('has complete, uniquely identified questions with answers', () => {
    expect(objectiveBank.total).toBe(questions.length);
    expect(new Set(questions.map((question) => question.id)).size).toBe(questions.length);

    for (const question of questions) {
      expect(['true-false', 'single-choice']).toContain(question.type);
      expect(typeof question.stem).toBe('string');
      expect(question.stem.length).toBeGreaterThan(0);
      expect(typeof question.source).toBe('string');

      if (question.type === 'true-false') {
        expect(typeof question.answer).toBe('boolean');
      } else {
        const keys = question.options.map((option) => option.key);
        expect(keys).toEqual(['A', 'B', 'C', 'D']);
        expect(keys).toContain(question.answer);
        expect(question.options.every((option) => option.text.length > 0)).toBe(true);
      }
    }
  });

  it('keeps the verified 2025 paper at 30 true/false and 30 single-choice questions', () => {
    const paper = questions.filter((question) => question.paper === '2025年真题');

    expect(paper.filter((question) => question.type === 'true-false')).toHaveLength(30);
    expect(paper.filter((question) => question.type === 'single-choice')).toHaveLength(30);
  });

  it('contains all restorable objective questions and the 150 supplemental items', () => {
    expect(questions).toHaveLength(344);
    expect(new Set(questions.map((question) => question.paper))).toEqual(new Set([
      '2025年真题', '2024年真题', '2025年模拟卷', '教材补充题',
    ]));
    expect(questions.every((question) => question.evidence && question.evidence.length > 0)).toBe(true);

    const count = (paper, type) => questions.filter((question) => (
      question.paper === paper && question.type === type
    )).length;
    expect(count('2024年真题', 'true-false')).toBe(40);
    expect(count('2024年真题', 'single-choice')).toBe(34);
    expect(count('2025年模拟卷', 'true-false')).toBe(30);
    expect(count('2025年模拟卷', 'single-choice')).toBe(30);
    expect(count('教材补充题', 'true-false')).toBe(75);
    expect(count('教材补充题', 'single-choice')).toBe(75);

    const units = {};
    questions.filter((question) => question.paper === '教材补充题').forEach((question) => {
      units[question.unit] = (units[question.unit] ?? 0) + 1;
    });
    expect(units).toEqual({
      '第一部分 油气开发地质概述（课本第二章）': 15,
      '第二部分 油气钻井工程概述（课本第四章）': 30,
      '第三部分 固井与完井工程概述（课本第五章）': 45,
      '第四部分（上）油气田开发概述（课本第六章）': 16,
      '第四部分（下）油气田开发概述（课本第六章）': 19,
      '第五部分 采油采气工程概述（课本第七章）': 25,
    });
  });
});

describe('objective quiz helpers', () => {
  it('judges both answer shapes', () => {
    const tf = { type: 'true-false', answer: true };
    const mc = { type: 'single-choice', options: [{ key: 'A', text: '甲' }, { key: 'B', text: '乙' }], answer: 'B' };

    expect(judgeObjectiveAnswer(tf, true)).toBe(true);
    expect(judgeObjectiveAnswer(tf, false)).toBe(false);
    expect(judgeObjectiveAnswer(mc, 'B')).toBe(true);
    expect(judgeObjectiveAnswer(mc, 'A')).toBe(false);
  });

  it('filters by type and paper and can emulate a fixed shuffle', () => {
    const sample = [
      { id: 'a', paper: '2024年真题', type: 'true-false' },
      { id: 'b', paper: '2025年真题', type: 'single-choice' },
      { id: 'c', paper: '2025年真题', type: 'true-false' },
    ];

    expect(buildObjectiveSession(sample, { stats: {}, wrong: [] }, { type: 'true-false' }).map((item) => item.id)).toEqual(['a', 'c']);
    expect(buildObjectiveSession(sample, { stats: {}, wrong: [] }, { paper: '2025年真题' }).map((item) => item.id)).toEqual(['b', 'c']);
    expect(objectivePaperOptions(sample).map((option) => option.label)).toEqual(['全部试卷', '2024年真题', '2025年真题']);
    expect(buildObjectiveSession(sample, { stats: {}, wrong: [] }, { shuffle: true, random: () => 0 }).map((item) => item.id)).toEqual(['b', 'c', 'a']);
  });

  it('records attempts and maintains the wrong set', () => {
    let quiz = recordObjectiveAnswer({ stats: {}, wrong: [] }, '2025-tf-01', false);
    expect(quiz.stats['2025-tf-01']).toEqual({ attempts: 1, correct: 0, wrong: 1, lastCorrect: false });
    expect(quiz.wrong).toEqual(['2025-tf-01']);

    quiz = recordObjectiveAnswer(quiz, '2025-tf-01', true);
    expect(quiz.stats['2025-tf-01']).toEqual({ attempts: 2, correct: 1, wrong: 1, lastCorrect: true });
    expect(quiz.wrong).toEqual([]);
  });

  it('drops invalid saved quiz records and summaries only known questions', () => {
    const quiz = normalizeObjectiveQuiz({
      stats: {
        '2025-tf-01': { attempts: '2', correct: 1, wrong: 1, lastCorrect: false },
        '2025-tf-02': { attempts: 0, correct: 0, wrong: 0 },
        'BAD': { attempts: 1 },
      },
      wrong: ['2025-tf-01', '2025-tf-02', 'BAD', 3],
    });

    expect(quiz).toEqual({
      stats: { '2025-tf-01': { attempts: 2, correct: 1, wrong: 1, lastCorrect: false } },
      wrong: ['2025-tf-01'],
    });
    expect(objectiveSummary(questions, quiz)).toMatchObject({
      total: questions.length,
      answered: 1,
      wrong: 1,
    });
  });

  it('renders readable answer labels', () => {
    expect(objectiveAnswerLabel({ type: 'true-false', answer: false })).toBe('错误（×）');
    expect(objectiveAnswerLabel({
      type: 'single-choice',
      options: [{ key: 'A', text: '甲' }, { key: 'B', text: '乙' }],
      answer: 'B',
    })).toBe('B. 乙');
  });
});
