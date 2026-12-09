import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import objectiveBank from '../../public/data/objective-questions.json';
import { ObjectivePracticePage } from './ObjectivePracticePage';

const renderPage = (overrides = {}) => renderToStaticMarkup(
  <ObjectivePracticePage
    questions={objectiveBank.questions}
    quiz={{ stats: {}, wrong: [] }}
    {...overrides}
  />,
);

describe('objective practice page', () => {
  it('shows the paper summary and start controls', () => {
    const markup = renderPage();

    expect(markup).toContain('刷题');
    expect(markup).toContain('判断题');
    expect(markup).toContain('选择题');
    expect(markup).toContain('试卷');
    expect(markup).toContain('2025年真题');
    expect(markup).toContain('教材补充题');
    expect(markup).toContain('开始刷题');
    expect(markup).toContain('答案以教材为准');
    expect(markup).toContain('随机顺序');
  });

  it('reflects saved wrong questions', () => {
    const markup = renderPage({
      quiz: {
        stats: { '2025-tf-01': { attempts: 1, correct: 0, wrong: 1, lastCorrect: false } },
        wrong: ['2025-tf-01'],
      },
    });

    expect(markup).toContain('只刷错题');
    expect(markup).toContain('1');
  });

  it('shows a loading or error message before the bank arrives', () => {
    expect(renderToStaticMarkup(<ObjectivePracticePage questions={[]} />)).toContain('正在载入客观题');
    expect(renderToStaticMarkup(<ObjectivePracticePage questions={[]} loadError="载入失败" />)).toContain('载入失败');
  });
});
