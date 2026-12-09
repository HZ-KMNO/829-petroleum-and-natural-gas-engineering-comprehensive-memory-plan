import { Check, ChevronRight, ListChecks, RotateCcw, Trophy, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import {
  OBJECTIVE_TYPE_OPTIONS,
  buildObjectiveSession,
  judgeObjectiveAnswer,
  objectiveAnswerLabel,
  objectivePaperOptions,
  objectiveSummary,
  objectiveTypeLabel,
} from '../objectiveQuiz';

const initialConfig = { type: 'all', paper: 'all', wrongOnly: false, shuffle: false };

export function ObjectivePracticePage({ questions = [], quiz = { stats: {}, wrong: [] }, loadError = '', onRecordAnswer = () => {} }) {
  const [config, setConfig] = useState(initialConfig);
  const [phase, setPhase] = useState('idle');
  const [session, setSession] = useState([]);
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState(null);
  const [results, setResults] = useState([]);

  const summary = useMemo(() => objectiveSummary(questions, quiz), [questions, quiz]);
  const pool = useMemo(() => buildObjectiveSession(questions, quiz, config), [questions, quiz, config]);
  const paperOptions = useMemo(() => objectivePaperOptions(questions), [questions]);
  const scopeQuestions = useMemo(
    () => (config.paper === 'all' ? questions : questions.filter((question) => question.paper === config.paper)),
    [config.paper, questions],
  );
  const trueFalseCount = scopeQuestions.filter((question) => question.type === 'true-false').length;
  const singleChoiceCount = scopeQuestions.filter((question) => question.type === 'single-choice').length;

  const startWith = (nextConfig) => {
    const nextPool = buildObjectiveSession(questions, quiz, nextConfig);
    if (!nextPool.length) return;
    setConfig(nextConfig);
    setSession(nextPool);
    setIndex(0);
    setSelected(null);
    setResults([]);
    setPhase('practice');
  };

  const exitPractice = () => {
    setPhase('idle');
    setSession([]);
    setIndex(0);
    setSelected(null);
    setResults([]);
  };

  const answerQuestion = (choice) => {
    if (phase !== 'practice' || selected !== null) return;
    const question = session[index];
    if (!question) return;
    const correct = judgeObjectiveAnswer(question, choice);
    setSelected(choice);
    setResults((current) => [...current, { id: question.id, correct }]);
    onRecordAnswer(question.id, correct);
  };

  const nextQuestion = () => {
    if (selected === null) return;
    if (index + 1 >= session.length) {
      setPhase('done');
      return;
    }
    setIndex((current) => current + 1);
    setSelected(null);
  };

  if (!questions.length) {
    return (
      <section className="page quiz-page">
        <header className="page-header">
          <div>
            <p className="date-label">历年真题 · 客观题</p>
            <h1>刷题</h1>
          </div>
        </header>
        <div className="empty-state"><ListChecks size={28} /><p>{loadError || '正在载入客观题…'}</p></div>
      </section>
    );
  }

  if (phase === 'practice') {
    const question = session[index];
    const answered = selected !== null;
    const progress = Math.round(((index + (answered ? 1 : 0)) / session.length) * 100);
    const isChoice = question.type === 'single-choice';
    const choices = isChoice
      ? question.options ?? []
      : [
        { key: true, text: '正确' },
        { key: false, text: '错误' },
      ];
    return (
      <section className="page quiz-page">
        <header className="quiz-session-head">
          <button type="button" className="back-button" onClick={exitPractice}>退出</button>
          <div className="quiz-session-meta">
            <span className={`quiz-type-badge quiz-type-${question.type}`}>{objectiveTypeLabel(question.type)}</span>
            <span className="quiz-source">{question.source}</span>
          </div>
          <strong className="quiz-count">第 {index + 1} / {session.length} 题</strong>
        </header>
        <div className="quiz-progress" aria-hidden="true"><span style={{ width: `${progress}%` }} /></div>

        <article className="quiz-card">
          <p className="quiz-stem">{question.stem}</p>
          <div className={`quiz-options${isChoice ? '' : ' is-binary'}`}>
            {choices.map((choice) => {
              const isAnswer = choice.key === question.answer;
              const isSelected = selected === choice.key;
              const className = [
                'quiz-option',
                answered && isAnswer ? 'is-correct' : '',
                answered && isSelected && !isAnswer ? 'is-wrong' : '',
                answered && isAnswer && !isSelected ? 'is-answer' : '',
              ].filter(Boolean).join(' ');
              return (
                <button
                  type="button"
                  className={className}
                  key={String(choice.key)}
                  onClick={() => answerQuestion(choice.key)}
                  disabled={answered}
                  aria-pressed={isSelected}
                >
                  <span className="quiz-option-key">{isChoice ? choice.key : (choice.key ? '√' : '×')}</span>
                  <span className="quiz-option-text">{choice.text}</span>
                  {answered && isAnswer && <Check className="quiz-option-mark" size={17} />}
                  {answered && isSelected && !isAnswer && <X className="quiz-option-mark" size={17} />}
                </button>
              );
            })}
          </div>

          {answered && (
            <div className={`quiz-feedback${selected === question.answer ? ' is-correct' : ' is-wrong'}`}>
              {selected === question.answer
                ? <><Check size={18} /><span>回答正确</span></>
                : <><X size={18} /><span>回答错误，正确答案：{objectiveAnswerLabel(question)}</span></>}
            </div>
          )}

          {answered && question.evidence && (
            <div className="quiz-evidence">
              <span>教材依据</span>
              <p>{question.evidence}</p>
            </div>
          )}
          {answered && question.note && <p className="quiz-note">备注：{question.note}</p>}

          {answered && (
            <button type="button" className="primary-button quiz-next" onClick={nextQuestion}>
              {index + 1 >= session.length ? '查看结果' : '下一题'}
              <ChevronRight size={17} />
            </button>
          )}
        </article>
      </section>
    );
  }

  if (phase === 'done') {
    const correctCount = results.filter((result) => result.correct).length;
    const accuracy = results.length ? Math.round((correctCount / results.length) * 100) : 0;
    const wrongQuestions = session.filter((question, position) => (
      results[position] && !results[position].correct
    ));
    return (
      <section className="page quiz-page">
        <header className="page-header">
          <div>
            <p className="date-label">本轮结果</p>
            <h1>刷题完成</h1>
          </div>
        </header>

        <div className="quiz-result-card">
          <div className="quiz-result-icon"><Trophy size={26} /></div>
          <strong className="quiz-result-score">{correctCount} / {results.length}</strong>
          <p>本轮正确率 {accuracy}%{wrongQuestions.length ? `，还有 ${wrongQuestions.length} 道错题` : '，全部答对'}</p>
          <div className="quiz-result-actions">
            {wrongQuestions.length > 0 && (
              <button type="button" className="primary-button" onClick={() => startWith({ ...config, wrongOnly: true })}>
                再刷错题（{wrongQuestions.length}）
              </button>
            )}
            <button type="button" className="secondary-button" onClick={() => startWith({ ...config, wrongOnly: false })}>
              <RotateCcw size={16} />重新开始
            </button>
            <button type="button" className="secondary-button" onClick={exitPractice}>返回设置</button>
          </div>
        </div>

        {wrongQuestions.length > 0 && (
          <div className="quiz-wrong-list">
            <h2>本轮错题</h2>
            {wrongQuestions.map((question) => (
              <div className="quiz-wrong-item" key={question.id}>
                <span className={`quiz-type-badge quiz-type-${question.type}`}>{objectiveTypeLabel(question.type)}</span>
                <p>{question.stem}</p>
                <span className="quiz-wrong-answer">正确答案：{objectiveAnswerLabel(question)}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="page quiz-page">
      <header className="page-header">
        <div>
          <p className="date-label">历年真题 · 客观题</p>
          <h1>刷题</h1>
        </div>
        <div className="result-count"><strong>{summary.answered}</strong><span>/ {summary.total} 已答</span></div>
      </header>

      <div className="quiz-intro">
        <div className="quiz-intro-icon"><ListChecks size={26} /></div>
        <div>
          <h2>判断题 {trueFalseCount} 道 · 选择题 {singleChoiceCount} 道</h2>
          <p>答案以教材为准，教材补充题为按教材自编题，手写标注只作参考。按顺序或随机抽题，答完立即对答案。</p>
        </div>
      </div>

      <div className="quiz-stat-grid">
        <div className="quiz-stat">
          <strong>{summary.answered}</strong>
          <span>已答 / {summary.total}</span>
        </div>
        <div className="quiz-stat">
          <strong>{summary.accuracy}%</strong>
          <span>正确率</span>
        </div>
        <div className="quiz-stat">
          <strong>{summary.wrong}</strong>
          <span>错题</span>
        </div>
      </div>

      <div className="quiz-config">
        <div className="quiz-config-row">
          <span className="quiz-config-label">试卷</span>
          <div className="quiz-chips">
            {paperOptions.map((option) => (
              <button
                type="button"
                className={`quiz-chip${config.paper === option.id ? ' is-active' : ''}`}
                key={option.id}
                onClick={() => setConfig((current) => ({ ...current, paper: option.id }))}
              >
                {option.label}
                <span>{option.id === 'all' ? questions.length : questions.filter((question) => question.paper === option.id).length}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="quiz-config-row">
          <span className="quiz-config-label">题型</span>
          <div className="quiz-chips">
            {OBJECTIVE_TYPE_OPTIONS.map((option) => (
              <button
                type="button"
                className={`quiz-chip${config.type === option.id ? ' is-active' : ''}`}
                key={option.id}
                onClick={() => setConfig((current) => ({ ...current, type: option.id }))}
              >
                {option.label}
                <span>{option.id === 'all' ? scopeQuestions.length : scopeQuestions.filter((question) => question.type === option.id).length}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="quiz-config-row">
          <span className="quiz-config-label">选项</span>
          <div className="quiz-chips">
            <button
              type="button"
              className={`quiz-chip${config.wrongOnly ? ' is-active' : ''}`}
              onClick={() => setConfig((current) => ({ ...current, wrongOnly: !current.wrongOnly }))}
              disabled={summary.wrong === 0}
              title={summary.wrong === 0 ? '还没有错题' : ''}
            >
              只刷错题<span>{summary.wrong}</span>
            </button>
            <button
              type="button"
              className={`quiz-chip${config.shuffle ? ' is-active' : ''}`}
              onClick={() => setConfig((current) => ({ ...current, shuffle: !current.shuffle }))}
            >
              随机顺序
            </button>
          </div>
        </div>
        <button
          type="button"
          className="primary-button quiz-start"
          onClick={() => startWith(config)}
          disabled={pool.length === 0}
        >
          开始刷题（{pool.length} 题）<ChevronRight size={17} />
        </button>
      </div>
    </section>
  );
}
